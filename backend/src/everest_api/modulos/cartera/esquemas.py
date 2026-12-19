import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from everest_api.modulos.catalogo.esquemas import Precio
from everest_api.modulos.ventas.modelos import MedioPago


class AbonoCrear(BaseModel):
    cliente_id: uuid.UUID
    valor: Precio = Field(gt=0)
    medio_pago: MedioPago
    referencia: str | None = Field(
        default=None, max_length=60, description="Número de la transacción en Nequi o el banco"
    )


class AplicacionSalida(BaseModel):
    venta_numero: str
    valor: Decimal
    saldo_restante: Decimal


class ReciboSalida(BaseModel):
    id: uuid.UUID
    numero: str
    fecha: datetime
    cliente_id: uuid.UUID
    valor: Decimal
    medio_pago: MedioPago
    referencia: str | None
    eliminado_en: datetime | None
    deuda_restante: Decimal
    # A qué facturas se aplicó: queda guardado aunque el formulario no lo muestre
    aplicado_a: list[AplicacionSalida]


class DeudorSalida(BaseModel):
    """Fila del formulario de abonos: el total por cliente, sin desglosar sus facturas."""

    cliente_id: uuid.UUID
    nombre: str
    celular: str | None
    deuda: Decimal
    vencido: Decimal
    deuda_desde: datetime = Field(description="Fecha de la compra más antigua sin pagar")
    dias_mora: int


class ResumenCartera(BaseModel):
    total: Decimal
    vencido: Decimal
    clientes_con_deuda: int
    clientes_en_mora: int


class CuentaSalida(BaseModel):
    venta_id: uuid.UUID
    venta_numero: str
    fecha: datetime
    valor_inicial: Decimal
    saldo: Decimal
    vence: date


class EstadoCuentaCliente(BaseModel):
    cliente_id: uuid.UUID
    deuda: Decimal
    saldo_a_favor: Decimal
    cuentas: list[CuentaSalida]


class Eliminacion(BaseModel):
    motivo: str = Field(min_length=5, max_length=300)


class ReciboResumen(BaseModel):
    id: uuid.UUID
    numero: str
    fecha: datetime
    cliente_id: uuid.UUID
    cliente_nombre: str
    valor: Decimal
    medio_pago: MedioPago
    referencia: str | None
    eliminado_en: datetime | None
    motivo_eliminacion: str | None
