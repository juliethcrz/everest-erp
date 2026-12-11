import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel

from everest_api.core.esquemas import EsquemaSalida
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
