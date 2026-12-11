import uuid
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field

from everest_api.core.esquemas import EsquemaSalida


def _normalizar_correo(valor: str) -> str:
    return valor.strip().lower()


Correo = Annotated[
    str,
    Field(max_length=120, pattern=r"^\s*[^@\s]+@[^@\s]+\.[^@\s]+\s*$"),
    AfterValidator(_normalizar_correo),
]
# Largo antes que complejo: 12 caracteres resisten más que 8 con símbolos (NIST SP 800-63B)
Contrasena = Annotated[str, Field(min_length=12, max_length=128)]


class PermisoSalida(EsquemaSalida):
    codigo: str
    descripcion: str


class RolSalida(BaseModel):
    id: uuid.UUID
    nombre: str
    descripcion: str | None
    es_del_sistema: bool
    permisos: list[str]


class UsuarioCrear(BaseModel):
    correo: Correo
    nombre: str = Field(min_length=2, max_length=120)
    contrasena: Contrasena
    sede_id: uuid.UUID | None = None
    roles: list[uuid.UUID] = Field(min_length=1, max_length=10)


class UsuarioActualizar(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=120)
    sede_id: uuid.UUID | None = None
    roles: list[uuid.UUID] | None = Field(default=None, min_length=1, max_length=10)


class NuevaContrasena(BaseModel):
    contrasena: Contrasena


class UsuarioSalida(BaseModel):
    id: uuid.UUID
    correo: str
    nombre: str
    sede_id: uuid.UUID | None
    activo: bool
    ultimo_acceso: datetime | None
    roles: list[str]
