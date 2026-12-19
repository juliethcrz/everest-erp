import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from everest_api.modulos.compras.modelos import FormaReintegro


class Reversion(BaseModel):
    """Lo que el botón «Revertir» haría con este registro, si todavía se puede."""

    etiqueta: str = Field(examples=["Anular la venta"])
    permiso: str
    disponible: bool = Field(description="Falso si ya se revirtió o si el usuario no tiene permiso")
    motivo_no_disponible: str | None


class RegistroBitacora(BaseModel):
    id: int
    fecha: datetime
    usuario: str
    entidad: str
    entidad_id: str
    accion: str
    descripcion: str = Field(examples=["Creó la venta VTA-000123 por $200.000"])
    antes: dict[str, Any] | None
    despues: dict[str, Any] | None
    ip: str | None
    reversion: Reversion | None = Field(description="Nulo si esta acción no se revierte")


class RevertirPedido(BaseModel):
    motivo: str = Field(min_length=5, max_length=300)
    # Solo aplica al anular una venta: qué pasa con lo que la clienta ya había pagado
    forma_reintegro: FormaReintegro = FormaReintegro.SALDO_A_FAVOR


class FiltrosBitacora(BaseModel):
    usuarios: list[str]
    entidades: list[str]
    acciones: list[str]


class RevertidoSalida(BaseModel):
    registro_id: int
    entidad: str
    entidad_id: uuid.UUID
    resultado: str = Field(examples=["La venta VTA-000123 quedó anulada"])
