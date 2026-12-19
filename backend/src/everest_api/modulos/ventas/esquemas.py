import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Self

from pydantic import BaseModel, Field, model_validator

from everest_api.core.esquemas import EsquemaSalida
from everest_api.modulos.catalogo.esquemas import Precio
from everest_api.modulos.compras.modelos import FormaReintegro
from everest_api.modulos.terceros.modelos import TipoDocumento
from everest_api.modulos.ventas.modelos import EstadoVenta, FormaPago, MedioPago

Porcentaje = Annotated[Decimal, Field(ge=0, le=100, max_digits=5, decimal_places=2)]


class ItemVentaCrear(BaseModel):
    variante_id: uuid.UUID
    cantidad: int = Field(gt=0, le=1_000)
    # El precio no viaja desde la pantalla: sale del catálogo, así nadie lo altera en el
    # camino. Lo que se negocia con la clienta es el descuento, en porcentaje o en pesos
    descuento_pct: Porcentaje = Decimal(0)
    descuento_valor: Precio = Decimal("0.00")

    @model_validator(mode="after")
    def _un_solo_descuento(self) -> Self:
        if self.descuento_pct and self.descuento_valor:
            raise ValueError("El descuento va en porcentaje o en pesos, no en ambos")
        return self


class PagoCrear(BaseModel):
    medio_pago: MedioPago
    valor: Precio = Field(gt=0)


class VentaCrear(BaseModel):
    sede_id: uuid.UUID
    # Toda venta queda ligada a un cliente con celular: no hay cliente «Mostrador» (RF-016)
    cliente_id: uuid.UUID
    forma_pago: FormaPago = FormaPago.CONTADO
    medio_pago: MedioPago | None = Field(
        default=None, description="Un solo medio para todo lo que se paga de contado"
    )
    pagos: list[PagoCrear] | None = Field(
        default=None,
        max_length=3,
        description="O el pago repartido: mitad en efectivo y mitad por Nequi (RF-049)",
    )
    saldo_aplicado: Precio = Field(
        default=Decimal("0.00"), description="Saldo a favor del cliente que se usa en la venta"
    )
    descuento_global_pct: Porcentaje = Decimal(0)
    observaciones: str | None = Field(default=None, max_length=500)
    items: list[ItemVentaCrear] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def _sin_repetidos(self) -> Self:
        variantes = [item.variante_id for item in self.items]
        if len(variantes) != len(set(variantes)):
            raise ValueError("Cada variante va una sola vez; suma las cantidades")
        if self.forma_pago == FormaPago.CREDITO and (self.medio_pago or self.pagos):
            raise ValueError("Una venta a crédito no lleva medio de pago: se paga con abonos")
        if self.medio_pago and self.pagos:
            raise ValueError("Indica un solo medio de pago o el pago repartido, no ambos")
        if self.pagos and len({p.medio_pago for p in self.pagos}) != len(self.pagos):
            raise ValueError("Cada medio de pago va una sola vez")
        return self


class ItemDevolucionVentaCrear(BaseModel):
    variante_id: uuid.UUID
    cantidad: int = Field(gt=0, le=1_000)


class Reintegro(BaseModel):
    motivo: str = Field(min_length=5, max_length=300)
    forma_reintegro: FormaReintegro = Field(
        default=FormaReintegro.SALDO_A_FAVOR,
        description="Qué pasa con lo que ya había pagado: saldo para un cambio o reembolso",
    )


class DevolucionVentaCrear(Reintegro):
    items: list[ItemDevolucionVentaCrear] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def _sin_repetidos(self) -> Self:
        variantes = [item.variante_id for item in self.items]
        if len(variantes) != len(set(variantes)):
            raise ValueError("Cada variante va una sola vez; suma las cantidades")
        return self


class ItemDevolucionVentaSalida(EsquemaSalida):
    variante_id: uuid.UUID
    cantidad: int
    valor: Decimal


class DevolucionVentaSalida(EsquemaSalida):
    id: uuid.UUID
    numero: str
    fecha: datetime
    venta_id: uuid.UUID
    motivo: str
    valor: Decimal
    aplicado_a_deuda: Decimal
    reintegro: Decimal
    forma_reintegro: FormaReintegro | None
    items: list[ItemDevolucionVentaSalida]


class ItemVentaSalida(BaseModel):
    variante_id: uuid.UUID
    sku: str
    descripcion: str
    cantidad: int
    precio_unitario: Decimal
    descuento: Decimal
    iva_pct: Decimal
    iva_valor: Decimal
    total: Decimal
    costo_total: Decimal | None


class VentaSalida(BaseModel):
    id: uuid.UUID
    numero: str
    fecha: datetime
    sede_id: uuid.UUID
    cliente_id: uuid.UUID
    cliente_nombre: str
    cliente_tipo_documento: TipoDocumento
    cliente_numero_documento: str | None
    forma_pago: FormaPago
    pagos: list[PagoCrear]
    estado: EstadoVenta
    subtotal: Decimal
    descuento: Decimal
    iva: Decimal
    total: Decimal
    saldo_aplicado: Decimal
    # Solo con el permiso costos.ver
    costo_total: Decimal | None
    ganancia: Decimal | None
    observaciones: str | None
    items: list[ItemVentaSalida]


class VentaResumen(BaseModel):
    id: uuid.UUID
    numero: str
    fecha: datetime
    cliente_nombre: str
    forma_pago: FormaPago
    medios_pago: list[MedioPago]
    estado: EstadoVenta
    total: Decimal
