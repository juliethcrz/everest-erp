import uuid
from typing import Self

from pydantic import BaseModel, Field, model_validator

from everest_api.core.esquemas import EsquemaSalida
from everest_api.modulos.terceros.modelos import TipoDocumento


class _DatosContacto(BaseModel):
    telefono: str | None = Field(default=None, max_length=30)
    correo: str | None = Field(default=None, max_length=120)
    direccion: str | None = Field(default=None, max_length=200)
    ciudad: str | None = Field(default=None, max_length=80)
    notas: str | None = Field(default=None, max_length=1000)


class ProveedorCrear(_DatosContacto):
    nombre: str = Field(min_length=2, max_length=150)
    tipo_documento: TipoDocumento = TipoDocumento.NIT
    numero_documento: str | None = Field(default=None, pattern=r"^[0-9A-Za-z-]{3,20}$")
    dias_credito: int = Field(default=0, ge=0, le=180)

    @model_validator(mode="after")
    def _documento_coherente(self) -> Self:
        sin_numero = self.numero_documento is None
        if sin_numero != (self.tipo_documento == TipoDocumento.SIN_IDENTIFICAR):
            raise ValueError("El número de documento va solo si el tipo no es SIN_IDENTIFICAR")
        return self


class ProveedorActualizar(_DatosContacto):
    nombre: str | None = Field(default=None, min_length=2, max_length=150)
    dias_credito: int | None = Field(default=None, ge=0, le=180)


class ProveedorSalida(EsquemaSalida):
    id: uuid.UUID
    nombre: str
    tipo_documento: TipoDocumento
    numero_documento: str | None
    telefono: str | None
    correo: str | None
    direccion: str | None
    ciudad: str | None
    notas: str | None
    dias_credito: int
    activo: bool
