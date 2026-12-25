import uuid
from datetime import datetime
from typing import Annotated, Self

from pydantic import BaseModel, BeforeValidator, Field, model_validator

from everest_api.core.esquemas import EsquemaSalida
from everest_api.modulos.terceros.modelos import TipoDocumento
from everest_api.modulos.territorio.esquemas import Ubicacion


def _normalizar_celular(valor: object) -> object:
    """Acepta «310 456 7890», «+57 3104567890» o «310-456-7890» y guarda 3104567890."""
    if not isinstance(valor, str):
        return valor
    digitos = "".join(c for c in valor if c.isdigit())
    if len(digitos) == 12 and digitos.startswith("57"):
        digitos = digitos[2:]
    return digitos


Celular = Annotated[
    str,
    BeforeValidator(_normalizar_celular),
    Field(pattern=r"^3\d{9}$", description="Celular colombiano de 10 dígitos"),
]
CodigoMunicipio = Annotated[str, Field(pattern=r"^\d{5}$", description="Código DIVIPOLA")]


class DocumentoCoherente(BaseModel):
    tipo_documento: TipoDocumento
    numero_documento: str | None = Field(default=None, pattern=r"^[0-9A-Za-z-]{3,20}$")

    @model_validator(mode="after")
    def _documento_coherente(self) -> Self:
        # El documento es opcional: si no llega número y nadie eligió un tipo, queda sin
        # identificar. Elegir un tipo (CC, NIT...) sí obliga a escribir el número
        if self.numero_documento is None:
            if "tipo_documento" in self.model_fields_set and (
                self.tipo_documento != TipoDocumento.SIN_IDENTIFICAR
            ):
                raise ValueError("Indique el número de documento o deje el tipo sin seleccionar")
            self.tipo_documento = TipoDocumento.SIN_IDENTIFICAR
        elif self.tipo_documento == TipoDocumento.SIN_IDENTIFICAR:
            raise ValueError("Seleccione el tipo de documento")
        return self


class ProveedorCrear(DocumentoCoherente):
    nombre: str = Field(min_length=2, max_length=150)
    tipo_documento: TipoDocumento = TipoDocumento.NIT
    celular: Celular | None = None
    correo: str | None = Field(default=None, max_length=120)
    direccion: str | None = Field(default=None, max_length=200)
    municipio_codigo: CodigoMunicipio | None = None
    dias_credito: int = Field(default=0, ge=0, le=180)


class ProveedorActualizar(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=150)
    celular: Celular | None = None
    correo: str | None = Field(default=None, max_length=120)
    direccion: str | None = Field(default=None, max_length=200)
    municipio_codigo: CodigoMunicipio | None = None
    dias_credito: int | None = Field(default=None, ge=0, le=180)


class ProveedorSalida(BaseModel):
    id: uuid.UUID
    nombre: str
    tipo_documento: TipoDocumento
    numero_documento: str | None
    celular: str | None
    correo: str | None
    direccion: str | None
    ubicacion: Ubicacion | None
    dias_credito: int
    activo: bool


class NotaCrear(BaseModel):
    texto: str = Field(min_length=2, max_length=1000)


class NotaSalida(EsquemaSalida):
    id: uuid.UUID
    texto: str
    autor_nombre: str
    creado_en: datetime
