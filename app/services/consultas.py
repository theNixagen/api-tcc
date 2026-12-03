from typing import Literal

from fastapi import HTTPException
from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy import func, or_, select

from app.models.evento import Evento
from app.models.leitura import Leitura, MetadadosLeitura
from app.models.portaria import Portaria


class Filtros(BaseModel):
    placa: str | None = Field(None, max_length=10)
    inicio: AwareDatetime | None = None
    fim: AwareDatetime | None = None
    portaria_id: int | None = Field(None, ge=1)
    tipo: Literal["entrada", "saida"] | None = None
    status: Literal["pendente", "processando", "concluida", "erro"] | None = None
    resultado: Literal["aceita", "revisao", "sem_placa", "rejeitada"] | None = None


class FiltrosPaginados(Filtros):
    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)


class FiltrosLeituras(FiltrosPaginados):
    limit: int = Field(default=20, ge=1, le=100)


def filtro_comum(filtros, horario, tipo, portaria):
    if filtros.inicio and filtros.fim and filtros.inicio > filtros.fim:
        raise HTTPException(422, "Período inicial maior que o final")
    condicoes = [
        coluna == valor
        for coluna, valor in (
            (portaria, filtros.portaria_id),
            (tipo, filtros.tipo),
            (Leitura.status, filtros.status),
            (Leitura.resultado, filtros.resultado),
        )
        if valor is not None
    ]
    if filtros.inicio is not None:
        condicoes.append(horario >= filtros.inicio)
    if filtros.fim is not None:
        condicoes.append(horario <= filtros.fim)
    return condicoes


def consulta_eventos(filtros):
    consulta = select(
        Evento.id, Evento.placa, Evento.tipo_evento, Evento.data_hora,
        Evento.leitura_id, Portaria.nome.label("portaria"), Leitura.status, Leitura.resultado,
    ).select_from(Evento).outerjoin(Portaria, Portaria.id == Evento.portaria_id).outerjoin(
        Leitura, Leitura.id == Evento.leitura_id,
    ).where(*filtro_comum(filtros, Evento.data_hora, Evento.tipo_evento, Evento.portaria_id))
    if filtros.placa:
        consulta = consulta.where(Evento.placa == filtros.placa.upper().replace("-", ""))
    return consulta.order_by(Evento.data_hora.desc(), Evento.id.desc())


def consulta_leituras(filtros):
    placas_eventos = select(Evento.placa).where(Evento.leitura_id == Leitura.id)
    placas_ocr = select(MetadadosLeitura.placa).where(
        MetadadosLeitura.leitura_id == Leitura.id, MetadadosLeitura.evento_id.is_(None),
        MetadadosLeitura.placa != "",
    )
    placas = placas_eventos.correlate(Leitura).union(placas_ocr.correlate(Leitura)).subquery()
    consulta = select(
        Leitura.id, Leitura.nome_arquivo, Leitura.status, Leitura.resultado, Leitura.direcao,
        Leitura.capturado_em, Leitura.criado_em, Leitura.iniciado_em, Leitura.finalizado_em,
        Leitura.tentativas, Leitura.erro, Portaria.nome.label("portaria"),
        select(func.aggregate_strings(placas.c.placa, ", ")).scalar_subquery().label("placas"),
    ).select_from(Leitura).outerjoin(Portaria, Portaria.id == Leitura.portaria_id).where(
        *filtro_comum(filtros, Leitura.capturado_em, Leitura.direcao, Leitura.portaria_id)
    )
    if filtros.placa:
        placa = filtros.placa.upper().replace("-", "")
        consulta = consulta.where(or_(placas_eventos.where(Evento.placa == placa).exists(), placas_ocr.where(MetadadosLeitura.placa == placa).exists()))
    return consulta.order_by(Leitura.capturado_em.desc(), Leitura.id.desc())


def paginar(db, consulta, limit, offset):
    ids = consulta.with_only_columns(consulta.selected_columns.id, maintain_column_froms=True).order_by(None)
    total = db.scalar(select(func.count()).select_from(ids.subquery()))
    itens = db.execute(consulta.limit(limit).offset(offset)).mappings()
    return {"itens": [dict(item) for item in itens], "total": total, "limit": limit, "offset": offset}
