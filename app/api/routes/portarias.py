from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import exigir_papeis, usuario_atual
from app.db.session import get_db
from app.models.portaria import Portaria
from app.services.auditoria_service import estado_auditavel, salvar_auditoria

router = APIRouter(prefix="/portarias", tags=["portarias"])


class CadastroPortaria(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    nome: str = Field(min_length=1, max_length=80)


@router.get("")
def listar(db: Session = Depends(get_db), _=Depends(usuario_atual)):
    return [{"id": p.id, "nome": p.nome} for p in db.scalars(select(Portaria).order_by(Portaria.nome))]


def gravar(db, portaria, acao, usuario, antes=None):
    try:
        salvar_auditoria(db, portaria, acao, usuario, antes)
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(409, "Nome de portaria já cadastrado ou portaria em uso") from error


def buscar(db, portaria_id):
    portaria = db.get(Portaria, portaria_id)
    if portaria is None:
        raise HTTPException(404, "Portaria não encontrada")
    return portaria


@router.post("", status_code=201)
def criar(dados: CadastroPortaria, db: Session = Depends(get_db), usuario=Depends(exigir_papeis("admin"))):
    portaria = Portaria(nome=dados.nome)
    db.add(portaria)
    gravar(db, portaria, "criar", usuario)
    return {"id": portaria.id, "nome": portaria.nome}


@router.put("/{portaria_id}")
def editar(portaria_id: int, dados: CadastroPortaria, db: Session = Depends(get_db), usuario=Depends(exigir_papeis("admin"))):
    portaria = buscar(db, portaria_id)
    antes = estado_auditavel(portaria)
    portaria.nome = dados.nome
    gravar(db, portaria, "editar", usuario, antes)
    return {"id": portaria.id, "nome": portaria.nome}


@router.delete("/{portaria_id}", status_code=204)
def excluir(portaria_id: int, db: Session = Depends(get_db), usuario=Depends(exigir_papeis("admin"))) -> None:
    portaria = buscar(db, portaria_id)
    antes = estado_auditavel(portaria)
    db.delete(portaria)
    gravar(db, portaria, "excluir", usuario, antes)
