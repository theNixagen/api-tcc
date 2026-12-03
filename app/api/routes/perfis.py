from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import exigir_papeis
from app.db.session import get_db
from app.models.perfil import Perfil
from app.schemas.usuario import Permissao
from app.services.auditoria_service import estado_auditavel, salvar_auditoria

router = APIRouter(prefix="/perfis", tags=["perfis"], dependencies=[Depends(exigir_papeis("admin"))])


class CadastroPerfil(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, from_attributes=True)

    nome: str = Field(min_length=1, max_length=80)
    permissoes: list[Permissao] = Field(max_length=3)


class PerfilResponse(CadastroPerfil):
    id: int


@router.get("", response_model=list[PerfilResponse])
def listar(db: Session = Depends(get_db)):
    return list(db.scalars(select(Perfil).order_by(Perfil.nome)))


def salvar(db, perfil, acao, usuario, antes=None):
    try:
        salvar_auditoria(db, perfil, acao, usuario, antes)
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(409, "Nome de perfil já cadastrado ou perfil em uso") from error


def buscar(db, perfil_id):
    perfil = db.get(Perfil, perfil_id, with_for_update=True)
    if perfil is None:
        raise HTTPException(404, "Perfil não encontrado")
    return perfil


@router.post("", response_model=PerfilResponse, status_code=201)
def criar(dados: CadastroPerfil, db: Session = Depends(get_db), usuario=Depends(exigir_papeis("admin"))):
    perfil = Perfil(nome=dados.nome, permissoes=dados.permissoes)
    db.add(perfil)
    salvar(db, perfil, "criar", usuario)
    return perfil


@router.put("/{perfil_id}", response_model=PerfilResponse)
def editar(perfil_id: int, dados: CadastroPerfil, db: Session = Depends(get_db), usuario=Depends(exigir_papeis("admin"))):
    perfil = buscar(db, perfil_id)
    antes = estado_auditavel(perfil)
    perfil.nome, perfil.permissoes = dados.nome, dados.permissoes
    salvar(db, perfil, "editar", usuario, antes)
    return perfil


@router.delete("/{perfil_id}", status_code=204)
def excluir(perfil_id: int, db: Session = Depends(get_db), usuario=Depends(exigir_papeis("admin"))) -> None:
    perfil = buscar(db, perfil_id)
    antes = estado_auditavel(perfil)
    db.delete(perfil)
    salvar(db, perfil, "excluir", usuario, antes)
