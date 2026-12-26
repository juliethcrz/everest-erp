import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, Field, computed_field, model_validator

from everest_api.core.esquemas import EsquemaSalida
from everest_api.core.tipos import MedioPago
from everest_api.modulos.catalogo.esquemas import Precio
from everest_api.modulos.compras.modelos import (
    EstadoCompra,
    EstadoCuentaPorPagar,
    EstadoOrden,
    FormaPagoCompra,
    FormaReintegro,
    RepartoFlete,
    TipoMovimientoSaldo,
)


class ComprasDeProveedor(BaseModel):
    """Cómo va la relación con un proveedor: lo comprado, lo que se debe y el flete."""

    proveedor_id: uuid.UUID
    comprado_12_meses: Decimal
    numero_compras: int
    ultima_compra: date | None
    flete_pct: Decimal = Field(description="Flete sobre la mercancía en los últimos 12 meses")
    por_pagar: Decimal
    vencido: Decimal
    saldo_a_favor: Decimal


class UltimoCosto(BaseModel):
    """Lo último que se le pagó a un proveedor por un producto, antes del flete (RF-107)."""

    variante_id: uuid.UUID
    costo_unitario: Decimal
    fecha: date
    compra: str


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
    reparto_flete: RepartoFlete = RepartoFlete.POR_VALOR
    factura_proveedor: str | None = Field(default=None, max_length=40)
    transportadora: str | None = Field(default=None, max_length=80)
    observaciones: str | None = Field(default=None, max_length=500)
    items: list[ItemCompraCrear] = Field(min_length=1, max_length=100)
    # A crédito se puede pagar una parte al recibir: el 50 % que cobra Samytex al despachar
    pago_inicial: Precio = Decimal("0.00")
    medio_pago_inicial: MedioPago | None = None

    @model_validator(mode="after")
    def _validar(self) -> Self:
        variantes = [item.variante_id for item in self.items]
        if len(variantes) != len(set(variantes)):
            raise ValueError("Cada variante debe aparecer una sola vez; sume las cantidades")
        total = sum((i.costo_unitario * i.cantidad for i in self.items), self.transporte)
        if self.saldo_aplicado > total:
            raise ValueError("El saldo aplicado no puede superar el total de la compra")
        if self.pago_inicial:
            if self.forma_pago == FormaPagoCompra.CONTADO:
                raise ValueError("El pago inicial solo aplica a compras a crédito")
            if self.medio_pago_inicial is None:
                raise ValueError("Indique el medio del pago inicial")
            if self.pago_inicial >= total - self.saldo_aplicado:
                raise ValueError("Si el pago es total al recibir, registre la compra de contado")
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
    descripcion: str
    cantidad: int
    costo_unitario: Decimal
    costo_unitario_final: Decimal
    total: Decimal
    es_adicional: bool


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
    reparto_flete: RepartoFlete
    flete_pct: Decimal = Field(description="El flete como porcentaje de la mercancía")
    orden_id: uuid.UUID | None
    factura_proveedor: str | None
    transportadora: str | None
    observaciones: str | None
    items: list[ItemCompraSalida]


class CompraResumen(EsquemaSalida):
    id: uuid.UUID
    numero: str
    fecha: datetime
    proveedor_id: uuid.UUID
    proveedor_nombre: str
    forma_pago: FormaPagoCompra
    estado: EstadoCompra
    factura_proveedor: str | None
    subtotal: Decimal
    transporte: Decimal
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
            raise ValueError("Cada variante debe aparecer una sola vez; sume las cantidades")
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


# --- Órdenes de compra -----------------------------------------------------------------


class ItemOrdenCrear(BaseModel):
    variante_id: uuid.UUID
    cantidad: int = Field(gt=0, le=10_000)
    costo_acordado: Precio


class OrdenCrear(BaseModel):
    proveedor_id: uuid.UUID
    sede_id: uuid.UUID
    forma_pago: FormaPagoCompra = FormaPagoCompra.CONTADO
    llegada_esperada: date | None = None
    desde_sugerencias: bool = False
    observaciones: str | None = Field(default=None, max_length=500)
    items: list[ItemOrdenCrear] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def _sin_repetidos(self) -> Self:
        variantes = [item.variante_id for item in self.items]
        if len(variantes) != len(set(variantes)):
            raise ValueError("Cada variante debe aparecer una sola vez; sume las cantidades")
        return self


class ItemOrdenSalida(BaseModel):
    variante_id: uuid.UUID
    sku: str
    descripcion: str
    cantidad: int
    cantidad_recibida: int
    pendiente: int
    costo_acordado: Decimal
    valor: Decimal


class OrdenSalida(BaseModel):
    id: uuid.UUID
    numero: str
    fecha: datetime
    proveedor_id: uuid.UUID
    proveedor: str
    sede_id: uuid.UUID
    forma_pago: FormaPagoCompra
    llegada_esperada: date | None
    estado: EstadoOrden
    desde_sugerencias: bool
    observaciones: str | None
    unidades: int
    recibidas: int
    valor: Decimal
    items: list[ItemOrdenSalida]


class ItemRecibido(BaseModel):
    variante_id: uuid.UUID
    cantidad: int = Field(gt=0, le=10_000)
    costo_unitario: Precio = Field(description="El costo de la factura del proveedor")


class RecepcionCrear(BaseModel):
    """Lo que de verdad llegó contra una orden: puede ser menos, más u otros productos."""

    fecha: datetime | None = None
    factura_proveedor: str | None = Field(default=None, max_length=40)
    transportadora: str | None = Field(default=None, max_length=80)
    transporte: Precio = Decimal("0.00")
    reparto_flete: RepartoFlete = RepartoFlete.POR_VALOR
    saldo_aplicado: Precio = Decimal("0.00")
    observaciones: str | None = Field(default=None, max_length=500)
    items: list[ItemRecibido] = Field(min_length=1, max_length=100)


class Motivo(BaseModel):
    motivo: str = Field(min_length=5, max_length=300)


# --- Sugerencias de compra -------------------------------------------------------------


class EstadoSugerencia(StrEnum):
    AGOTADO = "AGOTADO"
    POR_AGOTARSE = "POR_AGOTARSE"
    BAJO_MINIMO = "BAJO_MINIMO"
    ESTANCADO = "ESTANCADO"


class Sugerencia(BaseModel):
    variante_id: uuid.UUID
    sku: str
    descripcion: str
    estado: EstadoSugerencia
    stock: int
    stock_minimo: int
    en_camino: int
    venta_semanal: Decimal
    dias_que_alcanza: int | None
    cantidad_sugerida: int
    costo_estimado: Decimal | None
    proveedor_id: uuid.UUID | None
    proveedor: str | None
    razon: str


class ResumenCompras(BaseModel):
    comprado_mes: Decimal
    comprado_mes_anterior: Decimal
    recepciones_mes: int
    ordenes_abiertas: int
    pendiente_por_recibir: Decimal
    proxima_llegada: date | None
    flete_mes: Decimal
    flete_mes_pct: Decimal
    saldo_a_favor_proveedores: Decimal


# --- Cuentas por pagar (RF-081) ---------------------------------------------------


class PagoProveedorCrear(BaseModel):
    valor: Precio = Field(gt=0)
    medio_pago: MedioPago
    referencia: str | None = Field(default=None, max_length=60)


class PagoProveedorSalida(EsquemaSalida):
    id: uuid.UUID
    numero: str
    fecha: datetime
    valor: Decimal
    medio_pago: MedioPago
    referencia: str | None
    anulado_en: datetime | None
    motivo_anulacion: str | None


class CuentaPorPagarSalida(BaseModel):
    id: uuid.UUID
    compra_id: uuid.UUID
    compra_numero: str
    factura_proveedor: str | None
    proveedor_id: uuid.UUID
    proveedor: str
    fecha_compra: datetime
    valor_inicial: Decimal
    pagado: Decimal
    saldo: Decimal
    fecha_vencimiento: date
    dias_para_vencer: int = Field(description="Negativo si ya venció")
    estado: EstadoCuentaPorPagar


class CuentaPorPagarDetalle(CuentaPorPagarSalida):
    pagos: list[PagoProveedorSalida]


class DeudaConProveedor(BaseModel):
    proveedor_id: uuid.UUID
    proveedor: str
    saldo: Decimal
    vencido: Decimal


class ResumenPorPagar(BaseModel):
    total: Decimal
    vencido: Decimal
    vence_en_7_dias: Decimal
    cuentas: int
    por_proveedor: list[DeudaConProveedor]
