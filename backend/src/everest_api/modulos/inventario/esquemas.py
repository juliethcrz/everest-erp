import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any, Self

from pydantic import BaseModel, Field, model_validator

from everest_api.core.esquemas import EsquemaSalida
from everest_api.modulos.catalogo.esquemas import Precio
from everest_api.modulos.inventario.modelos import TipoMovimiento


class SedeSalida(EsquemaSalida):
    id: uuid.UUID
    nombre: str
    ciudad: str


class Existencia(BaseModel):
    variante_id: uuid.UUID
    sku: str
    producto: str
    atributos: dict[str, Any]
    cantidad: int
    stock_minimo: int
    bajo_minimo: bool
    # Solo con el permiso costos.ver; para el resto viaja en null
    costo_promedio: Decimal | None


class LineaKardex(BaseModel):
    fecha: datetime
    tipo: TipoMovimiento
    entrada: int
    salida: int
    saldo: int
    costo_total: Decimal | None
    documento_tipo: str | None
    documento_id: uuid.UUID | None
    observaciones: str | None


class Kardex(BaseModel):
    variante_id: uuid.UUID
    sku: str
    sede_id: uuid.UUID
    saldo_actual: int
    movimientos: list[LineaKardex]


class TipoAjuste(StrEnum):
    ENTRADA = "ENTRADA"
    SALIDA = "SALIDA"
    SALDO_INICIAL = "SALDO_INICIAL"


class AjusteCrear(BaseModel):
    sede_id: uuid.UUID
    variante_id: uuid.UUID
    tipo: TipoAjuste
    cantidad: int = Field(gt=0, le=10_000)
    # Obligatorio para entradas: cada unidad que entra necesita su costo para el PEPS
    costo_unitario: Precio | None = None
    motivo: str = Field(min_length=5, max_length=300)

    @model_validator(mode="after")
    def _costo_si_entra(self) -> Self:
        entra = self.tipo != TipoAjuste.SALIDA
        if entra and self.costo_unitario is None:
            raise ValueError("Una entrada necesita el costo unitario")
        if not entra and self.costo_unitario is not None:
            raise ValueError("Una salida toma el costo de los lotes; no debe indicarse")
        return self


class AjusteSalida(BaseModel):
    movimiento_id: uuid.UUID
    tipo: TipoMovimiento
    cantidad: int
    costo_total: Decimal
    saldo: int


# --- Pantalla de inventario -------------------------------------------------------------


class EstadoStock(StrEnum):
    DISPONIBLE = "DISPONIBLE"
    BAJO = "BAJO"
    AGOTADO = "AGOTADO"


class FiltroExistencias(StrEnum):
    """Las pestañas de la pantalla. SIN_VENTAS: hay unidades pero nadie las compró en 90 días."""

    DISPONIBLE = "DISPONIBLE"
    BAJO = "BAJO"
    AGOTADO = "AGOTADO"
    SIN_VENTAS = "SIN_VENTAS"


class ProductoEnBodega(BaseModel):
    variante_id: uuid.UUID
    producto_id: uuid.UUID
    sku: str
    nombre: str
    detalle: str
    categoria: str
    precio: Decimal
    cantidad: int
    stock_minimo: int
    estado: EstadoStock
    sin_ventas: bool
    costo_promedio: Decimal | None
    valor: Decimal | None = Field(description="Lo que costó lo que hay en bodega (PEPS)")
    vendidas_30_dias: int
    ultima_venta: datetime | None


class PaginaExistencias(BaseModel):
    elementos: list[ProductoEnBodega]
    total: int
    todos: int
    conteos: dict[FiltroExistencias, int]


class ValorPorCategoria(BaseModel):
    categoria: str
    unidades: int
    valor: Decimal
    participacion_pct: Decimal


class PanoramaInventario(BaseModel):
    referencias: int
    unidades: int
    valor_costo: Decimal | None
    valor_venta: Decimal
    margen_potencial_pct: Decimal | None
    conteos: dict[FiltroExistencias, int]
    valor_sin_ventas: Decimal | None
    unidades_sin_ventas: int
    entradas_30_dias: int
    salidas_30_dias: int
    por_categoria: list[ValorPorCategoria] = Field(
        description="A costo para quien ve costos; si no, a precio de venta"
    )
    por_reponer: list[ProductoEnBodega]


class LoteEnBodega(BaseModel):
    fecha_entrada: datetime
    origen: str
    cantidad_inicial: int
    cantidad_disponible: int
    costo_unitario: Decimal | None


class FichaInventario(BaseModel):
    producto: ProductoEnBodega
    lotes: list[LoteEnBodega]
    vendidas_90_dias: int
    kardex: list[LineaKardex]
