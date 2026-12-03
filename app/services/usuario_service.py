from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import ADMIN_PASSWORD, ADMIN_USERNAME, PAPEIS_VALIDOS
from app.models.perfil import Perfil
from app.models.usuario import Usuario
from app.services.auth_service import hash_senha
from app.services.auditoria_service import estado_auditavel, salvar_auditoria


def criar_admin_inicial(db: Session) -> None:
    if not ADMIN_USERNAME or not ADMIN_PASSWORD:
        return

    if db.scalar(select(Usuario).where(Usuario.username == ADMIN_USERNAME)) is None:
        usuario = Usuario(
            username=ADMIN_USERNAME,
            senha_hash=hash_senha(ADMIN_PASSWORD),
            papel="admin",
        )
        db.add(usuario)
        salvar_auditoria(db, usuario, "criar", None)
        db.commit()


def validar_perfil(db, perfil_id):
    if perfil_id is not None and db.get(Perfil, perfil_id) is None:
        raise HTTPException(422, "Perfil de acesso não encontrado")


def criar_usuario(db: Session, username: str, senha: str, papel: str, *, permissoes=None, perfil_id=None, responsavel=None) -> Usuario:
    if papel not in PAPEIS_VALIDOS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Papel invalido")

    perfil_id = perfil_id if papel == "operador" else None
    validar_perfil(db, perfil_id)
    usuario = Usuario(
        username=username, senha_hash=hash_senha(senha), papel=papel,
        permissoes=permissoes if papel == "operador" else None, perfil_id=perfil_id,
    )
    db.add(usuario)
    try:
        if responsavel:
            salvar_auditoria(db, usuario, "criar", responsavel)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Usuario ja existe")

    db.refresh(usuario)
    return usuario


def listar_usuarios(db: Session) -> list[Usuario]:
    return list(db.scalars(select(Usuario).order_by(Usuario.id)).all())


def editar_usuario(
    db: Session,
    usuario_id: int,
    username: str,
    papel: str,
    ativo: bool,
    senha: str | None,
    *, permissoes=None, atualizar_permissoes=False, perfil_id=None, atualizar_perfil=False, responsavel=None,
) -> Usuario:
    if papel not in PAPEIS_VALIDOS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Papel invalido")

    usuario = buscar_usuario(db, usuario_id)
    antes = estado_auditavel(usuario) if responsavel else None
    usuario.username = username
    usuario.papel = papel
    usuario.ativo = ativo
    if atualizar_perfil or papel == "admin":
        perfil_id = perfil_id if papel == "operador" else None
        validar_perfil(db, perfil_id)
        usuario.perfil_id = perfil_id
    if atualizar_permissoes or papel == "admin":
        usuario.permissoes = permissoes if papel == "operador" else None
    if senha:
        usuario.senha_hash = hash_senha(senha)

    try:
        if responsavel:
            salvar_auditoria(db, usuario, "editar", responsavel, antes)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Usuario ja existe")

    db.refresh(usuario)
    return usuario


def excluir_usuario(db: Session, usuario_id: int, *, responsavel=None) -> None:
    usuario = buscar_usuario(db, usuario_id)
    db.delete(usuario)
    if responsavel:
        salvar_auditoria(db, usuario, "excluir", responsavel, estado_auditavel(usuario))
    db.commit()


def buscar_usuario(db: Session, usuario_id: int) -> Usuario:
    usuario = db.get(Usuario, usuario_id)
    if usuario is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuario nao encontrado")
    return usuario
