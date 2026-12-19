from decimal import Decimal

from pydantic import BaseModel, Field

from everest_api.core.esquemas import EsquemaSalida
from everest_api.modulos.catalogo.esquemas import Precio
from everest_api.modulos.ventas.esquemas import Porcentaje


class EmpresaSalida(EsquemaSalida):
    nombre: str
    nit: str | None
    direccion: str | None
    ciudad: str | None
    telefono: str | None
    correo: str | None
    moneda: str
    zona_horaria: str
    meta_ventas_mensual: Decimal
    margen_objetivo_pct: Decimal
    ticket_objetivo: Decimal | None
    descuento_maximo_pct: Decimal


class EmpresaActualizar(BaseModel):
    nombre: str | None = Field(default=None, min_length=2, max_length=150)
    nit: str | None = Field(default=None, max_length=20)
    direccion: str | None = Field(default=None, max_length=200)
    ciudad: str | None = Field(default=None, max_length=80)
    telefono: str | None = Field(default=None, max_length=30)
    correo: str | None = Field(default=None, max_length=120)
    meta_ventas_mensual: Precio | None = None
    margen_objetivo_pct: Porcentaje | None = None
    ticket_objetivo: Precio | None = None
    descuento_maximo_pct: Porcentaje | None = None
