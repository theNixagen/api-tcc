from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import exigir_permissao
from app.api.routes.alpr import resposta_leitura, resumo_fila
from app.db.session import get_db
from app.models.leitura import Leitura, MetadadosLeitura, RevisaoLeitura
from app.schemas.leitura import LeituraResponse, RevisaoRequest
from app.services.consultas import FiltrosLeituras, consulta_leituras, paginar
from app.services.evidencias import imagem_da_leitura, ler
from app.services.auth_service import UsuarioAutenticado
from app.services.leitura_service import reprocessar, revisar_metadado, revisar_sem_deteccao

router = APIRouter(prefix="/leituras", tags=["leituras"], dependencies=[Depends(exigir_permissao("consultar"))])


@router.get("")
def listar(
    filtros: Annotated[FiltrosLeituras, Query()],
    db: Session = Depends(get_db),
):
    return paginar(db, consulta_leituras(filtros), filtros.limit, filtros.offset)


@router.get("/fila")
def fila(db: Session = Depends(get_db)):
    return resumo_fila(db)


@router.get("/{leitura_id}", response_model=LeituraResponse)
def detalhe(leitura_id: int, db: Session = Depends(get_db)):
    leitura = db.get(Leitura, leitura_id)
    if leitura is None:
        raise HTTPException(404, "Leitura nao encontrada")
    return resposta_leitura(db, leitura)


@router.get("/{leitura_id}/imagem")
def imagem(leitura_id: int, db: Session = Depends(get_db)):
    leitura = db.get(Leitura, leitura_id)
    content = imagem_da_leitura(leitura) if leitura else None
    if content is None:
        raise HTTPException(404, "Imagem nao disponivel ou removida pela retencao")
    # Nao reproduz Content-Type enviado pelo camera (poderia servir HTML ativo).
    mime = "application/octet-stream"
    if content.startswith(b"\xff\xd8\xff"):
        mime = "image/jpeg"
    elif content.startswith(b"\x89PNG\r\n\x1a\n"):
        mime = "image/png"
    elif content.startswith(b"RIFF") and content[8:12] == b"WEBP":
        mime = "image/webp"
    return Response(content, media_type=mime, headers={
        "Content-Disposition": f'inline; filename="leitura_{leitura_id}.jpg"',
        "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store",
    })


@router.get("/deteccoes/{metadado_id}/recorte")
def recorte(metadado_id: int, db: Session = Depends(get_db)):
    chave = db.scalar(select(MetadadosLeitura.recorte_objeto).where(MetadadosLeitura.id == metadado_id))
    content = ler(chave) if chave else None
    if content is None:
        raise HTTPException(404, "Recorte indisponível")
    return Response(content, media_type="image/jpeg", headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.post("/{leitura_id}/reprocessar", status_code=202, dependencies=[Depends(exigir_permissao("revisar"))])
def reenviar(leitura_id: int, db: Session = Depends(get_db)):
    leitura = reprocessar(db, leitura_id)
    return {"id": leitura.id, "status": leitura.status}


@router.post("/deteccoes/{metadado_id}/revisar")
def revisar(
    metadado_id: int, dados: RevisaoRequest, db: Session = Depends(get_db),
    usuario: UsuarioAutenticado = Depends(exigir_permissao("revisar")),
):
    revisar_metadado(db, metadado_id, dados, usuario)
    return {"detail": "Revisao registrada"}


@router.post("/{leitura_id}/revisar")
def revisar_imagem(
    leitura_id: int, dados: RevisaoRequest, db: Session = Depends(get_db),
    usuario: UsuarioAutenticado = Depends(exigir_permissao("revisar")),
):
    revisar_sem_deteccao(db, leitura_id, dados, usuario)
    return {"detail": "Revisao registrada"}


@router.get("/{leitura_id}/revisoes")
def auditoria(leitura_id: int, db: Session = Depends(get_db)):
    return [dict(item) for item in db.execute(select(
        RevisaoLeitura.id, RevisaoLeitura.metadado_id, RevisaoLeitura.username, RevisaoLeitura.acao,
        RevisaoLeitura.placa_anterior, RevisaoLeitura.placa_corrigida,
        RevisaoLeitura.motivo, RevisaoLeitura.evento_id, RevisaoLeitura.criado_em,
    ).where(RevisaoLeitura.leitura_id == leitura_id).order_by(RevisaoLeitura.id)).mappings()]
