from decimal import Decimal

from pydantic import BaseModel

from everest_api.core.esquemas import EsquemaSalida


class DepartamentoSalida(EsquemaSalida):
    codigo: str
    nombre: str


class MunicipioSalida(EsquemaSalida):
    codigo: str
    nombre: str
    departamento_codigo: str
    latitud: Decimal
    longitud: Decimal


class Ubicacion(BaseModel):
    """Cómo se muestra el lugar de un tercero: «Chiscas, Boyacá»."""

    municipio_codigo: str
    municipio: str
    departamento_codigo: str
    departamento: str
