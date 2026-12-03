from sqlalchemy.orm import Session

from app.models.auditoria import Auditoria
from app.models.camera import Camera
from app.models.perfil import Perfil
from app.models.portaria import Portaria
from app.models.usuario import Usuario


CAMPOS_AUDITADOS = {
    Camera: ("nome", "direcao", "ativo", "portaria_id"),
    Portaria: ("nome",),
    Usuario: ("username", "papel", "ativo", "perfil_id", "permissoes"),
    Perfil: ("nome", "permissoes"),
}


def auditar(db: Session, entidade: str, registro_id: int, acao: str, usuario, alteracoes: dict) -> None:
    db.add(Auditoria(
        entidade=entidade, registro_id=registro_id, acao=acao,
        usuario_id=usuario.id if usuario else None, usuario=usuario.username if usuario else "sistema",
        alteracoes=alteracoes,
    ))


def estado_auditavel(registro) -> dict:
    return {campo: getattr(registro, campo) for campo in CAMPOS_AUDITADOS[type(registro)]}


def salvar_auditoria(db: Session, registro, acao: str, usuario, antes=None) -> None:
    db.flush()
    auditar(db, registro.__tablename__, registro.id, acao, usuario, {
        "antes": antes,
        "depois": None if acao == "excluir" else estado_auditavel(registro),
    })
