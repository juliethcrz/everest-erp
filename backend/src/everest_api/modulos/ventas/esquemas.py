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
    # camino. Lo que se negocia con la clienta es el descuento
    descuento_pct: Porcentaje = Decimal(0)


class VentaCrear(BaseModel):
    sede_id: uuid.UUID
    cliente_id: uuid.UUID | None = Field(
        default=None, description="Si no llega, la venta queda a nombre de Consumidor final"
    )
    forma_pago: FormaPago = FormaPago.CONTADO
    medio_pago: MedioPago | None = Field(
        default=None, description="Obligatorio de contado, salvo que el saldo a favor cubra todo"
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
        if self.forma_pago == FormaPago.CREDITO and self.medio_pago is not None:
            raise ValueError("Una venta a crédito no lleva medio de pago: se paga con abonos")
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
    medio_pago: MedioPago | None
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
    medio_pago: MedioPago | None
    estado: EstadoVenta
    total: Decimal
