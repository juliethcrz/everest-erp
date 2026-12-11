import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Self

from pydantic import BaseModel, Field, computed_field, model_validator

from everest_api.core.esquemas import EsquemaSalida
from everest_api.modulos.catalogo.esquemas import Precio
from everest_api.modulos.compras.modelos import (
    EstadoCompra,
    FormaPagoCompra,
    FormaReintegro,
    TipoMovimientoSaldo,
)


class ItemCompraCrear(BaseModel):
    variante_id: uuid.UUID
    cantidad: int = Field(gt=0, le=10_000)
    costo_unitario: Precio


class CompraCrear(BaseModel):
    proveedor_id: uuid.UUID
    sede_id: uuid.UUID
    fecha: datetime | None = Field(default=None, description="Si no llega, se usa la hora actual")
    forma_pago: FormaPagoCompra
    transporte: Precio = Decimal("0.00")
    saldo_aplicado: Precio = Field(
        default=Decimal("0.00"), description="Saldo a favor del proveedor que se usa en esta compra"
    )
    observaciones: str | None = Field(default=None, max_length=500)
    items: list[ItemCompraCrear] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def _validar(self) -> Self:
        variantes = [item.variante_id for item in self.items]
        if len(variantes) != len(set(variantes)):
            raise ValueError("Cada variante va una sola vez; suma las cantidades")
        total = sum((i.costo_unitario * i.cantidad for i in self.items), self.transporte)
        if self.saldo_aplicado > total:
            raise ValueError("El saldo aplicado no puede superar el total de la compra")
        if self.fecha is not None:
            if self.fecha.tzinfo is None:
                raise ValueError("La fecha debe incluir zona horaria")
            if self.fecha > datetime.now(UTC):
                raise ValueError("La fecha de la compra no puede ser futura")
        return self


class Anulacion(BaseModel):
    motivo: str = Field(min_length=5, max_length=300)


class ItemCompraSalida(BaseModel):
    variante_id: uuid.UUID
    sku: str
    cantidad: int
    costo_unitario: Decimal
    costo_unitario_final: Decimal
    total: Decimal


class CompraSalida(BaseModel):
    id: uuid.UUID
    numero: str
    fecha: datetime
    proveedor_id: uuid.UUID
    proveedor: str
    sede_id: uuid.UUID
    forma_pago: FormaPagoCompra
    estado: EstadoCompra
    subtotal: Decimal
    transporte: Decimal
    total: Decimal
    saldo_aplicado: Decimal
    por_pagar: Decimal
    observaciones: str | None
    items: list[ItemCompraSalida]


class CompraResumen(EsquemaSalida):
    id: uuid.UUID
    numero: str
    fecha: datetime
    proveedor_id: uuid.UUID
    forma_pago: FormaPagoCompra
    estado: EstadoCompra
    total: Decimal


class ItemDevolucionCrear(BaseModel):
    variante_id: uuid.UUID
    cantidad: int = Field(gt=0, le=10_000)


class DevolucionCrear(BaseModel):
    motivo: str = Field(min_length=5, max_length=300)
    forma_reintegro: FormaReintegro = FormaReintegro.SALDO_A_FAVOR
    items: list[ItemDevolucionCrear] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def _sin_repetidos(self) -> Self:
        variantes = [item.variante_id for item in self.items]
        if len(variantes) != len(set(variantes)):
            raise ValueError("Cada variante va una sola vez; suma las cantidades")
        return self


class ItemDevolucionSalida(EsquemaSalida):
    variante_id: uuid.UUID
    cantidad: int
    costo_unitario: Decimal
    costo_unitario_final: Decimal


class DevolucionSalida(EsquemaSalida):
    id: uuid.UUID
    numero: str
    fecha: datetime
    compra_id: uuid.UUID
    proveedor_id: uuid.UUID
    forma_reintegro: FormaReintegro
    motivo: str
    valor: Decimal
    costo_inventario: Decimal
    items: list[ItemDevolucionSalida]

    @computed_field  # type: ignore[prop-decorator]
    @property
    def flete_perdido(self) -> Decimal:
        return self.costo_inventario - self.valor


class MovimientoSaldoSalida(EsquemaSalida):
    fecha: datetime
    tipo: TipoMovimientoSaldo
    valor: Decimal
    documento_tipo: str
    documento_id: uuid.UUID


class SaldoProveedor(BaseModel):
    proveedor_id: uuid.UUID
    saldo: Decimal
    movimientos: list[MovimientoSaldoSalida]
