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
            raise ValueError("Una salida toma el costo de los lotes: no lo indiques")
        return self


class AjusteSalida(BaseModel):
    movimiento_id: uuid.UUID
    tipo: TipoMovimiento
    cantidad: int
    costo_total: Decimal
    saldo: int
