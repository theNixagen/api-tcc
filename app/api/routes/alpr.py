from datetime import datetime, timedelta, timezone
from logging import getLogger
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import camera_atual
from app.db.session import get_db
from app.models.camera import Camera
from app.models.leitura import Leitura, MetadadosLeitura
from app.models.portaria import Portaria
from app.core.config import ALPR_MAX_ATTEMPTS, MINIO_ENDPOINT
from app.services.evidencias import guardar
from app.services.leitura_service import bloquear_admissao, direcao_da_leitura, portaria_da_leitura, verificar_cota
from app.schemas.leitura import (
    FilaStatusResponse, LeituraFilaResponse,
    LeituraAceitaResponse, LeituraResponse, MetadadosLeituraResponse,
)

router = APIRouter(tags=["alpr"])
logger = getLogger("uvicorn.error")


@router.post(
    "/alpr", status_code=status.HTTP_202_ACCEPTED, response_model=LeituraAceitaResponse
)
def alpr(
    request: Request,
    response: Response,
    imagem: UploadFile = File(...),
    capturado_em: datetime | None = Form(default=None),
    captura_id: UUID | None = Form(default=None),
    db: Session = Depends(get_db),
    camera: Camera = Depends(camera_atual),
) -> LeituraAceitaResponse:
    recebido_em = datetime.now(timezone.utc)
    if capturado_em is not None and (
        capturado_em.tzinfo is None or capturado_em.utcoffset() is None
        or capturado_em > recebido_em + timedelta(minutes=5)
    ):
        raise HTTPException(422, "capturado_em deve incluir fuso e nao pode estar no futuro")
    content = imagem.file.read(10 * 1024 * 1024 + 1)
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Imagem excede 10 MiB")
    if not content:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Imagem vazia")
    bloquear_admissao(db)
    if captura_id is not None:
        anterior = db.scalar(select(Leitura).where(
            Leitura.camera_id == camera.id, Leitura.captura_id == str(captura_id),
        ))
        if anterior is not None:
            response.headers["Location"] = f"{request.scope.get('root_path', '')}/alpr/{anterior.id}"
            return LeituraAceitaResponse(id=anterior.id, status=anterior.status)
    verificar_cota(db, len(content))
    if isinstance(camera, Camera):
        camera.ultimo_contato, camera.erro_captura = recebido_em, None
    imagem_objeto = None
    if MINIO_ENDPOINT:
        try:
            imagem_objeto = guardar(f"leituras/{camera.id}/{captura_id or uuid4()}/original", content)
        except Exception:
            logger.exception("Falha ao guardar original")
            raise HTTPException(503, "Armazenamento de imagens indisponível") from None
    leitura = Leitura(
        camera_id=camera.id,
        direcao=camera.direcao,
        nome_arquivo=imagem.filename or "imagem",
        content_type=imagem.content_type,
        imagem=None if imagem_objeto else content,
        imagem_objeto=imagem_objeto,
        captura_id=str(captura_id) if captura_id else None,
        portaria_id=getattr(camera, "portaria_id", None),
        tamanho_bytes=len(content),
        criado_em=recebido_em,
        capturado_em=capturado_em.astimezone(timezone.utc) if capturado_em else recebido_em,
        captura_informada=capturado_em is not None,
        tentativas_limite=ALPR_MAX_ATTEMPTS,
    )
    db.add(leitura)
    db.commit()
    db.refresh(leitura)
    response.headers["Location"] = f"{request.scope.get('root_path', '')}/alpr/{leitura.id}"
    return LeituraAceitaResponse(id=leitura.id, status=leitura.status)


class EstadoCamera(BaseModel):
    erro: str | None = Field(default=None, max_length=500)


@router.post("/alpr/camera/estado", status_code=204)
def informar_estado(dados: EstadoCamera, db: Session = Depends(get_db), camera: Camera = Depends(camera_atual)) -> None:
    camera.ultimo_contato = datetime.now(timezone.utc)
    camera.erro_captura = dados.erro
    db.commit()


@router.get("/alpr/fila", response_model=FilaStatusResponse)
def consultar_fila(
    db: Session = Depends(get_db),
    camera: Camera = Depends(camera_atual),
) -> FilaStatusResponse:
    return resumo_fila(db, camera.id)


def resumo_fila(db: Session, camera_id: int | None = None) -> FilaStatusResponse:
    filtros = [Leitura.camera_id == camera_id] if camera_id is not None else []
    contagens = dict(db.execute(
        select(Leitura.status, func.count(Leitura.id))
        .where(*filtros)
        .group_by(Leitura.status)
    ).all())
    primeira = db.scalar(
        select(Leitura)
        .where(*filtros, Leitura.status == "pendente")
        .order_by(Leitura.id)
        .limit(1)
    )
    return FilaStatusResponse(
        total=sum(contagens.values()),
        pendentes=contagens.get("pendente", 0),
        concluidas=contagens.get("concluida", 0),
        erros=contagens.get("erro", 0),
        processando=contagens.get("processando", 0),
        revisao=db.scalar(select(func.count(Leitura.id)).where(*filtros, Leitura.resultado == "revisao")),
        primeira_pendente=LeituraFilaResponse.model_validate(primeira) if primeira else None,
    )


@router.get("/alpr/{leitura_id}", response_model=LeituraResponse)
def consultar_leitura(
    leitura_id: int,
    db: Session = Depends(get_db),
    camera: Camera = Depends(camera_atual),
) -> LeituraResponse:
    leitura = db.scalar(
        select(Leitura).where(Leitura.id == leitura_id, Leitura.camera_id == camera.id)
    )
    if leitura is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Leitura nao encontrada")
    return resposta_leitura(db, leitura)


def resposta_leitura(db: Session, leitura: Leitura) -> LeituraResponse:
    metadados = db.scalars(
        select(MetadadosLeitura)
        .where(MetadadosLeitura.leitura_id == leitura.id)
        .order_by(MetadadosLeitura.id)
    ).all()
    em_revisao = leitura.resultado in ("revisao", "sem_placa")
    portaria_id = portaria_da_leitura(db, leitura) if em_revisao else leitura.portaria_id
    return LeituraResponse(
        id=leitura.id,
        portaria_id=portaria_id,
        portaria=db.scalar(select(Portaria.nome).where(Portaria.id == portaria_id)) if portaria_id else None,
        direcao=direcao_da_leitura(db, leitura) if em_revisao else leitura.direcao,
        status=leitura.status,
        nome_arquivo=leitura.nome_arquivo,
        content_type=leitura.content_type,
        tamanho_bytes=leitura.tamanho_bytes,
        criado_em=leitura.criado_em,
        finalizado_em=leitura.finalizado_em,
        duracao_ms=leitura.duracao_ms,
        erro=leitura.erro,
        detections=[MetadadosLeituraResponse.model_validate(item) for item in metadados],
        capturado_em=leitura.capturado_em,
        captura_informada=leitura.captura_informada,
        iniciado_em=leitura.iniciado_em,
        tentativas=leitura.tentativas,
        tentativas_limite=leitura.tentativas_limite,
        proxima_tentativa_em=leitura.proxima_tentativa_em,
        resultado=leitura.resultado,
        imagem_disponivel=bool(db.scalar(select(or_(Leitura.imagem_objeto.is_not(None), Leitura.imagem.is_not(None))).where(Leitura.id == leitura.id))),
    )
