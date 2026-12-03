from typing import Literal

from pydantic import BaseModel, Field

Permissao = Literal["consultar", "revisar", "relatorios"]


class UsuarioCreateRequest(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    senha: str = Field(min_length=1, max_length=200)
    papel: Literal["operador", "admin"]
    perfil_id: int | None = Field(default=None, ge=1)
    permissoes: list[Permissao] | None = Field(default=None, max_length=3)


class UsuarioUpdateRequest(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    papel: Literal["operador", "admin"]
    perfil_id: int | None = Field(default=None, ge=1)
    permissoes: list[Permissao] | None = Field(default=None, max_length=3)
    ativo: bool
    senha: str | None = Field(default=None, min_length=1, max_length=200)


class UsuarioResponse(BaseModel):
    id: int
    username: str
    papel: str
    perfil_id: int | None = Field(default=None, ge=1)
    permissoes: list[Permissao] | None = None
    ativo: bool
