import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field

from everest_api.core.esquemas import EsquemaSalida


def _a_centavos(valor: Decimal) -> Decimal:
    return valor.quantize(Decimal("0.01"))


# Todo valor de dinero llega normalizado a dos decimales: 89000 se guarda como 89000.00
Precio = Annotated[
    Decimal, Field(ge=0, max_digits=14, decimal_places=2), AfterValidator(_a_centavos)
]
PorcentajeIva = Annotated[Decimal, Field(ge=0, le=100, max_digits=5, decimal_places=2)]


class CategoriaCrear(BaseModel):
    nombre: str = Field(min_length=2, max_length=80)
    prefijo: str = Field(pattern=r"^[A-Z]{2,5}$")


class CategoriaSalida(EsquemaSalida):
    id: uuid.UUID
    nombre: str
    prefijo: str
    activo: bool


class VarianteCrear(BaseModel):
    atributos: dict[str, str] = Field(default_factory=dict, max_length=5)
    precio_venta: Precio
    stock_minimo: int = Field(default=0, ge=0)
    sku: str | None = Field(default=None, pattern=r"^[A-Z0-9-]{3,40}$")


class VarianteActualizar(BaseModel):
    atributos: dict[str, str] | None = Field(default=None, max_length=5)
    precio_venta: Precio | None = None
    stock_minimo: int | None = Field(default=None, ge=0)
    activo: bool | None = None


class VarianteSalida(EsquemaSalida):
    id: uuid.UUID
    sku: str
    atributos: dict[str, str]
    precio_venta: Decimal
    stock_minimo: int
    activo: bool


class ProductoCrear(BaseModel):
    codigo: str = Field(pattern=r"^[A-Z0-9-]{3,20}$")
    nombre: str = Field(min_length=3, max_length=150)
    descripcion: str | None = Field(default=None, max_length=500)
    categoria_id: uuid.UUID
    marca: str | None = Field(default=None, max_length=60)
    iva_pct: PorcentajeIva = Decimal("0")
    variantes: list[VarianteCrear] = Field(min_length=1, max_length=50)


class ProductoActualizar(BaseModel):
    nombre: str | None = Field(default=None, min_length=3, max_length=150)
    descripcion: str | None = Field(default=None, max_length=500)
    categoria_id: uuid.UUID | None = None
    marca: str | None = Field(default=None, max_length=60)
    iva_pct: PorcentajeIva | None = None
    activo: bool | None = None


class ProductoSalida(EsquemaSalida):
    id: uuid.UUID
    codigo: str
    nombre: str
    descripcion: str | None
    marca: str | None
    iva_pct: Decimal
    activo: bool
    categoria: CategoriaSalida
    variantes: list[VarianteSalida]


class CambioPrecio(EsquemaSalida):
    precio_anterior: Decimal | None
    precio_nuevo: Decimal
    responsable_nombre: str
    fecha: datetime
