from datetime import datetime, timedelta, timezone
from logging import getLogger

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.api.deps import exigir_papeis, exigir_permissao
from app.api.routes.alpr import resumo_fila
from app.core.config import CAMERA_OFFLINE_SECONDS, MINIO_BUCKET, MINIO_ENDPOINT, REPORT_TIMEZONE
from app.db.redis import get_redis
from app.db.session import get_db
from app.models.auditoria import Auditoria
from app.models.camera import Camera
from app.models.evento import Evento
from app.models.leitura import Leitura
from app.models.portaria import Portaria
from app.services.evidencias import cifra, cliente

router = APIRouter(tags=["operação"])
logger = getLogger("uvicorn.error")


@router.get("/health/live")
def vivo():
    return {"status": "ok"}


@router.get("/health/ready")
def pronto(request: Request, db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        get_redis().ping()
        if MINIO_ENDPOINT:
            cifra()
            if not cliente().bucket_exists(MINIO_BUCKET):
                raise RuntimeError("Bucket indisponível")
        if not request.app.state.fila_imagens.worker.is_alive():
            raise RuntimeError("Worker indisponível")
    except Exception:
        logger.exception("Verificação de prontidão falhou")
        raise HTTPException(503, "Serviço indisponível") from None
    return {"status": "ok"}


@router.get("/operacao", dependencies=[Depends(exigir_permissao("consultar"))])
def indicadores(db: Session = Depends(get_db)):
    agora = datetime.now(timezone.utc)
    hoje = agora.astimezone(REPORT_TIMEZONE).replace(hour=0, minute=0, second=0, microsecond=0)
    eventos = dict(db.execute(select(Evento.tipo_evento, func.count(Evento.id)).where(
        Evento.data_hora >= hoje, Evento.data_hora < hoje + timedelta(days=1),
    ).group_by(Evento.tipo_evento)).all())
    cameras = []
    for camera, portaria in db.execute(select(Camera, Portaria.nome).outerjoin(Portaria).where(Camera.ativo.is_(True)).order_by(Camera.nome)):
        estado = "sem_contato"
        if camera.ultimo_contato is not None:
            if (agora - camera.ultimo_contato).total_seconds() > CAMERA_OFFLINE_SECONDS:
                estado = "offline"
            else:
                estado = "erro" if camera.erro_captura else "online"
        cameras.append({
            "id": camera.id, "nome": camera.nome, "portaria": portaria, "status": estado,
            "ultimo_contato": camera.ultimo_contato, "erro": camera.erro_captura,
        })
    fila = resumo_fila(db)
    duracao = db.scalar(select(func.avg(Leitura.duracao_ms)).where(Leitura.finalizado_em >= hoje))
    motivos_alerta = {"offline": "sem comunicação", "erro": "falha de captura", "sem_contato": "aguardando primeiro contato"}
    alertas = [
        f"{item['nome']} · {motivos_alerta[item['status']]}"
        for item in cameras if item["status"] in motivos_alerta
    ]
    if fila.erros:
        alertas.append(f"{fila.erros} leitura(s) com falha de processamento")
    if fila.primeira_pendente and (agora - fila.primeira_pendente.criado_em).total_seconds() > 120:
        alertas.append("Há leitura aguardando há mais de dois minutos")
    return {
        "entradas": eventos.get("entrada", 0), "saidas": eventos.get("saida", 0),
        "fuso": REPORT_TIMEZONE.key, "fila": fila, "cameras": cameras,
        "tempo_medio_ms": duracao, "alertas": alertas,
    }


@router.get("/auditoria", dependencies=[Depends(exigir_papeis("admin"))])
def auditoria(db: Session = Depends(get_db), limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    total = db.scalar(select(func.count(Auditoria.id)))
    itens = list(db.scalars(select(Auditoria).order_by(Auditoria.id.desc()).limit(limit).offset(offset)))
    return {"itens": itens, "total": total}
