import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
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
    # camino. Lo que se negocia con el cliente es el descuento, en porcentaje o en pesos
    descuento_pct: Porcentaje = Decimal(0)
    descuento_valor: Precio = Decimal("0.00")

    @model_validator(mode="after")
    def _un_solo_descuento(self) -> Self:
        if self.descuento_pct and self.descuento_valor:
            raise ValueError("El descuento se indica en porcentaje o en pesos, no en ambos")
        return self


class PagoCrear(BaseModel):
    medio_pago: MedioPago
    valor: Precio = Field(gt=0)


def sin_repetidos(items: list[ItemVentaCrear]) -> None:
    variantes = [item.variante_id for item in items]
    if len(variantes) != len(set(variantes)):
        raise ValueError("Cada variante debe aparecer una sola vez; sume las cantidades")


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
        sin_repetidos(self.items)
        if self.forma_pago == FormaPago.CREDITO and self.medio_pago:
            # Lo que el cliente paga el día de la venta a crédito (abono inicial) va en pagos
            raise ValueError("En una venta a crédito, el abono inicial se registra en pagos")
        if self.medio_pago and self.pagos:
            raise ValueError("Indique un solo medio de pago o el pago dividido, no ambos")
        if self.pagos and len({p.medio_pago for p in self.pagos}) != len(self.pagos):
            raise ValueError("Cada medio de pago debe aparecer una sola vez")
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
            raise ValueError("Cada variante debe aparecer una sola vez; sume las cantidades")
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


class SituacionVenta(StrEnum):
    """Cómo va el cobro de una venta, para las pestañas de la lista (pantalla 2)."""

    COBRADA = "COBRADA"
    # A crédito con abonos: ya pagó una parte
    PENDIENTE = "PENDIENTE"
    # A crédito sin ningún abono
    CREDITO = "CREDITO"
    ANULADA = "ANULADA"


class VentaResumen(BaseModel):
    id: uuid.UUID
    numero: str
    fecha: datetime
    cliente_id: uuid.UUID
    cliente_nombre: str
    forma_pago: FormaPago
    medios_pago: list[MedioPago]
    estado: EstadoVenta
    situacion: SituacionVenta
    total: Decimal
    saldo: Decimal
    vence: date | None
    unidades: int
    lineas: int
    producto: str = Field(description="El primer producto; con varios, la lista dice cuántos")
    # Solo con el permiso costos.ver
    ganancia: Decimal | None
    margen_pct: Decimal | None


class IndicadorMes(BaseModel):
    total: Decimal
    numero_ventas: int
    variacion_pct: Decimal | None
    meta: Decimal
    meta_diaria: Decimal


class IndicadorMargenVentas(BaseModel):
    margen_pct: Decimal
    objetivo_pct: Decimal
    diferencia_pts: Decimal
    costo: Decimal


class IndicadorTicket(BaseModel):
    promedio: Decimal | None
    variacion_pct: Decimal | None


class IndicadorHistorico(BaseModel):
    total: Decimal
    numero_ventas: int
    primera_venta: date | None
    cobrado: Decimal
    pendiente: Decimal


class TotalesFiltro(BaseModel):
    total: Decimal
    cobrado: Decimal
    pendiente: Decimal


class VentaDelDia(BaseModel):
    dia: date
    total: Decimal


class ParticipacionMedio(BaseModel):
    medio: str = Field(description="Un medio de pago, o CREDITO para lo vendido fiado")
    valor: Decimal
    participacion_pct: Decimal


class MejorCliente(BaseModel):
    cliente_id: uuid.UUID
    nombre: str
    compras: int
    total: Decimal


class AvisoVentas(BaseModel):
    tipo: str
    titulo: str
    detalle: str
    accion: str
    enlace: str


class PanoramaVentas(BaseModel):
    """Lo de arriba y lo de abajo de la lista de ventas, para un rango de fechas."""

    desde: date
    hasta: date
    mes: IndicadorMes
    margen: IndicadorMargenVentas | None
    ticket: IndicadorTicket
    historico: IndicadorHistorico
    conteos: dict[SituacionVenta, int]
    totales: TotalesFiltro
    por_dia: list[VentaDelDia]
    medios: list[ParticipacionMedio]
    mejores_clientes: list[MejorCliente]
    avisos: list[AvisoVentas]


# --- Nueva venta ------------------------------------------------------------------------


class ProductoParaVender(BaseModel):
    """Lo que el buscador de la venta muestra de cada variante, con el stock de la sede."""

    variante_id: uuid.UUID
    sku: str
    nombre: str
    detalle: str
    precio: Decimal
    iva_pct: Decimal
    disponible: int
    stock_minimo: int


class CotizacionPedido(BaseModel):
    sede_id: uuid.UUID
    descuento_global_pct: Porcentaje = Decimal(0)
    items: list[ItemVentaCrear] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def _sin_repetidos(self) -> Self:
        sin_repetidos(self.items)
        return self


class LineaCotizada(BaseModel):
    variante_id: uuid.UUID
    sku: str
    descripcion: str
    cantidad: int
    precio_unitario: Decimal
    bruto: Decimal
    descuento: Decimal
    descuento_pct: Decimal
    iva: Decimal
    total: Decimal
    disponible: int
    costo: Decimal | None
    ganancia: Decimal | None
    problema: str | None = Field(description="Por qué esta línea no se puede vender así")


class Cotizacion(BaseModel):
    """Los mismos cálculos de la venta, sin registrar nada: la pantalla nunca suma precios."""

    lineas: list[LineaCotizada]
    unidades: int
    subtotal: Decimal
    descuento: Decimal
    iva: Decimal
    total: Decimal
    costo: Decimal | None
    ganancia: Decimal | None
    margen_pct: Decimal | None
    descuento_maximo_pct: Decimal
    valida: bool
