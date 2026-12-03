from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.api.deps import exigir_permissao
from app.db.session import get_db
from app.models.auditoria import Auditoria
from app.models.evento import Evento
from app.models.leitura import Leitura, MetadadosLeitura
from app.services.auditoria_service import auditar
from app.services.auth_service import UsuarioAutenticado
from app.services.consultas import Filtros, FiltrosPaginados, consulta_eventos, paginar
from app.services.evento_service import listar_acessos, listar_eventos_agrupados
from app.services.validacao_leitura import placa_valida

router = APIRouter(prefix="/eventos", tags=["eventos"])


@router.get("")
def listar_eventos(
    placa: str | None = Query(None, max_length=10), inicio: datetime | None = None, fim: datetime | None = None,
    limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: UsuarioAutenticado = Depends(exigir_permissao("consultar")),
) -> dict[str, Any]:
    return listar_eventos_agrupados(db, placa, inicio, fim, limit, offset)


@router.get("/acessos")
def acessos(
    placa: str | None = Query(None, max_length=10),
    entrada_inicio: datetime | None = None, entrada_fim: datetime | None = None,
    saida_inicio: datetime | None = None, saida_fim: datetime | None = None,
    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: UsuarioAutenticado = Depends(exigir_permissao("consultar")),
):
    return listar_acessos(db, placa, entrada_inicio, entrada_fim, saida_inicio, saida_fim, limit, offset)


@router.get("/registros", dependencies=[Depends(exigir_permissao("consultar"))])
def registros(filtros: Annotated[FiltrosPaginados, Query()], db: Session = Depends(get_db)):
    return paginar(db, consulta_eventos(filtros), filtros.limit, filtros.offset)


class CorrecaoEvento(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    placa: str = Field(min_length=7, max_length=10)
    motivo: str = Field(min_length=3, max_length=1000)


@router.patch("/{evento_id}")
def corrigir(evento_id: int, dados: CorrecaoEvento, db: Session = Depends(get_db),
            usuario=Depends(exigir_permissao("revisar"))):
    placa = dados.placa.upper().replace("-", "")
    if not placa_valida(placa):
        raise HTTPException(422, "Informe uma placa válida")
    evento = db.get(Evento, evento_id, with_for_update=True)
    if evento is None:
        raise HTTPException(404, "Evento não encontrado")
    if evento.placa != placa:
        auditar(db, "eventos", evento.id, "corrigir", usuario, {
            "antes": {"placa": evento.placa},
            "depois": {"placa": placa}, "motivo": dados.motivo,
        })
        evento.placa = placa
        db.execute(update(MetadadosLeitura).where(MetadadosLeitura.evento_id == evento.id).values(placa=placa))
        db.commit()
    return {"id": evento_id, "placa": placa}


@router.get("/{evento_id}/auditoria", dependencies=[Depends(exigir_permissao("consultar"))])
def historico(evento_id: int, db: Session = Depends(get_db)):
    return list(db.scalars(select(Auditoria).where(Auditoria.entidade == "eventos", Auditoria.registro_id == evento_id).order_by(Auditoria.id)))


@router.get("/{evento_id}", dependencies=[Depends(exigir_permissao("consultar"))])
def detalhe(evento_id: int, db: Session = Depends(get_db)):
    evento = db.execute(consulta_eventos(Filtros()).where(Evento.id == evento_id)).mappings().one_or_none()
    if evento is None:
        raise HTTPException(404, "Evento não encontrado")
    metadado = db.execute(select(
        MetadadosLeitura.id.label("metadado_id"), MetadadosLeitura.confianca_deteccao,
        MetadadosLeitura.confianca_ocr, MetadadosLeitura.recorte_objeto.is_not(None).label("recorte_disponivel"),
    ).where(MetadadosLeitura.evento_id == evento_id).limit(1)).mappings().first()
    imagem = False
    if evento["leitura_id"] is not None:
        imagem = db.scalar(select(or_(Leitura.imagem_objeto.is_not(None), Leitura.imagem.is_not(None))).where(
            Leitura.id == evento["leitura_id"],
        ))
    return {**evento, **(metadado or {}), "imagem_disponivel": bool(imagem)}
