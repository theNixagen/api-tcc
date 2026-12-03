import csv
from datetime import date, datetime
from io import StringIO
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import exigir_permissao
from app.core.config import REPORT_TIMEZONE
from app.db.session import get_db
from app.services.consultas import Filtros, FiltrosPaginados, consulta_eventos, consulta_leituras, paginar
from app.services.auth_service import UsuarioAutenticado
from app.services.evento_service import relatorio_acessos_diarios

router = APIRouter(prefix="/relatorios", tags=["relatorios"])


@router.get("/acessos-diarios")
def acessos_diarios(
    data: date | None = None,
    placa: str | None = None,
    limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: UsuarioAutenticado = Depends(exigir_permissao("relatorios")),
) -> dict[str, Any]:
    return relatorio_acessos_diarios(db, data or datetime.now(REPORT_TIMEZONE).date(), placa, limit, offset)


@router.get("/{origem}/previa", dependencies=[Depends(exigir_permissao("relatorios"))])
def previa(origem: Literal["eventos", "leituras"], filtros: Annotated[FiltrosPaginados, Query()],
           db: Session = Depends(get_db)):
    consulta = consulta_eventos(filtros) if origem == "eventos" else consulta_leituras(filtros)
    pagina = paginar(db, consulta, filtros.limit, filtros.offset)
    campo = "tipo_evento" if origem == "eventos" else "status"
    coluna = consulta.selected_columns[campo]
    registros = consulta.with_only_columns(coluna, maintain_column_froms=True).order_by(None).subquery()
    grupo = registros.c[campo]
    pagina["resumo"] = dict(db.execute(select(grupo, func.count()).group_by(grupo)).all())
    return pagina


def celula(valor):
    if isinstance(valor, datetime):
        return valor.astimezone(REPORT_TIMEZONE).isoformat()
    if isinstance(valor, str) and valor.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + valor
    return valor


@router.get("/{origem}.csv", dependencies=[Depends(exigir_permissao("relatorios"))])
def exportar(origem: Literal["eventos", "leituras"], filtros: Annotated[Filtros, Query()], db: Session = Depends(get_db)):
    consulta = consulta_eventos(filtros) if origem == "eventos" else consulta_leituras(filtros)

    def linhas():
        buffer = StringIO()
        writer = csv.writer(buffer)
        with db.execute(consulta.execution_options(yield_per=500)) as resultado:
            writer.writerow(resultado.keys())
            yield "\ufeff" + buffer.getvalue()
            for lote in resultado.partitions(500):
                buffer.seek(0)
                buffer.truncate()
                writer.writerows([celula(valor) for valor in linha] for linha in lote)
                yield buffer.getvalue()

    return StreamingResponse(linhas(), media_type="text/csv", headers={
        "Content-Disposition": f'attachment; filename="{origem}.csv"',
        "Cache-Control": "no-store",
    })
