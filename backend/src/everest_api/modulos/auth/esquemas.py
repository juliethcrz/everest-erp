import uuid

from pydantic import BaseModel, Field


class Credenciales(BaseModel):
    correo: str = Field(min_length=3, max_length=120)
    contrasena: str = Field(min_length=1, max_length=200)


class UsuarioActual(BaseModel):
    id: uuid.UUID
    nombre: str
    correo: str
    sede_id: uuid.UUID | None
    roles: list[str]
    permisos: list[str]


class Sesion(BaseModel):
    token_acceso: str
    tipo_token: str = "bearer"
    expira_en_segundos: int
    usuario: UsuarioActual
