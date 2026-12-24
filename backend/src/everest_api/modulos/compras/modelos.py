import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from everest_api.core.modelo_base import Base, ConAutor, ConFechas, ConId
from everest_api.core.tipos import MedioPago, columna_enum

if TYPE_CHECKING:
    from everest_api.modulos.catalogo.modelos import Variante
    from everest_api.modulos.terceros.modelos import Tercero


class FormaPagoCompra(StrEnum):
    CONTADO = "CONTADO"
    CREDITO = "CREDITO"


class EstadoCompra(StrEnum):
    REGISTRADA = "REGISTRADA"
    ANULADA = "ANULADA"


class EstadoOrden(StrEnum):
    POR_LLEGAR = "POR_LLEGAR"
    RECIBIDA_A_MEDIAS = "RECIBIDA_A_MEDIAS"
    CERRADA = "CERRADA"
    CANCELADA = "CANCELADA"


class RepartoFlete(StrEnum):
    POR_VALOR = "POR_VALOR"
    POR_UNIDADES = "POR_UNIDADES"


class FormaReintegro(StrEnum):
    SALDO_A_FAVOR = "SALDO_A_FAVOR"
    REEMBOLSO = "REEMBOLSO"


class TipoMovimientoSaldo(StrEnum):
    ABONO_DEVOLUCION = "ABONO_DEVOLUCION"
    USO_EN_COMPRA = "USO_EN_COMPRA"
    REINTEGRO_ANULACION = "REINTEGRO_ANULACION"


class OrdenCompra(ConId, ConFechas, ConAutor, Base):
    """Lo que se le pide al proveedor (RF-052). No mueve inventario: eso lo hace la recepción."""

    __tablename__ = "ordenes_compra"

    numero: Mapped[str] = mapped_column(String(20), unique=True)
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    proveedor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("terceros.id"), index=True)
    sede_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sedes.id"))
    llegada_esperada: Mapped[date | None] = mapped_column(Date)
    forma_pago: Mapped[FormaPagoCompra] = mapped_column(
        columna_enum(FormaPagoCompra, "forma_pago_compra")
    )
    estado: Mapped[EstadoOrden] = mapped_column(
        columna_enum(EstadoOrden, "estado_orden"), default=EstadoOrden.POR_LLEGAR
    )
    desde_sugerencias: Mapped[bool] = mapped_column(default=False)
    observaciones: Mapped[str | None] = mapped_column(String(500))

    items: Mapped[list["ItemOrdenCompra"]] = relationship(  # noqa: UP037
        back_populates="orden", cascade="all, delete-orphan"
    )
    proveedor: Mapped["Tercero"] = relationship()  # noqa: UP037


class ItemOrdenCompra(ConId, Base):
    __tablename__ = "items_orden_compra"
    __table_args__ = (
        CheckConstraint("cantidad > 0", name="cantidad_positiva"),
        CheckConstraint("cantidad_recibida >= 0", name="recibida_no_negativa"),
        CheckConstraint("costo_acordado >= 0", name="costo_no_negativo"),
    )

    orden_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ordenes_compra.id", ondelete="CASCADE"), index=True
    )
    variante_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("variantes.id"))
    cantidad: Mapped[int]
    # Lo que dijo el proveedor; el costo real sale al recibir, con el flete repartido
    costo_acordado: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    cantidad_recibida: Mapped[int] = mapped_column(default=0, server_default="0")

    orden: Mapped[OrdenCompra] = relationship(back_populates="items")
    variante: Mapped["Variante"] = relationship()  # noqa: UP037


class Compra(ConId, ConFechas, ConAutor, Base):
    """La recepción: lo que de verdad llegó (RF-053). Crea los lotes con su costo real."""

    __tablename__ = "compras"
    __table_args__ = (
        CheckConstraint("transporte >= 0", name="transporte_no_negativo"),
        CheckConstraint("total >= 0", name="total_no_negativo"),
        CheckConstraint("saldo_aplicado BETWEEN 0 AND total", name="saldo_aplicado_valido"),
    )

    numero: Mapped[str] = mapped_column(String(20), unique=True)
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    proveedor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("terceros.id"), index=True)
    sede_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sedes.id"))
    forma_pago: Mapped[FormaPagoCompra] = mapped_column(
        columna_enum(FormaPagoCompra, "forma_pago_compra")
    )
    estado: Mapped[EstadoCompra] = mapped_column(
        columna_enum(EstadoCompra, "estado_compra"), default=EstadoCompra.REGISTRADA
    )
    # El transporte se reparte en el costo de cada unidad: así el margen es real
    transporte: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    subtotal: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    total: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    # Parte del total cubierta con saldo a favor del proveedor: lo que se paga es la diferencia
    saldo_aplicado: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0"), server_default="0"
    )
    observaciones: Mapped[str | None] = mapped_column(String(500))
    orden_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ordenes_compra.id"), index=True)
    factura_proveedor: Mapped[str | None] = mapped_column(String(40))
    transportadora: Mapped[str | None] = mapped_column(String(80))
    reparto_flete: Mapped[RepartoFlete] = mapped_column(
        columna_enum(RepartoFlete, "reparto_flete"),
        default=RepartoFlete.POR_VALOR,
        server_default=RepartoFlete.POR_VALOR.value,
    )

    items: Mapped[list["ItemCompra"]] = relationship(  # noqa: UP037
        back_populates="compra", cascade="all, delete-orphan"
    )
    proveedor: Mapped["Tercero"] = relationship()  # noqa: UP037

    @property
    def proveedor_nombre(self) -> str:
        return self.proveedor.nombre


class ItemCompra(ConId, Base):
    __tablename__ = "items_compra"
    __table_args__ = (
        CheckConstraint("cantidad > 0", name="cantidad_positiva"),
        CheckConstraint("costo_unitario >= 0", name="costo_no_negativo"),
    )

    compra_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("compras.id", ondelete="CASCADE"), index=True
    )
    variante_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("variantes.id"), index=True)
    cantidad: Mapped[int]
    costo_unitario: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    costo_unitario_final: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    total: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    # Llegó sin estar en la orden: caso frecuente con los proveedores de San Victorino (RF-054)
    es_adicional: Mapped[bool] = mapped_column(default=False, server_default="false")

    compra: Mapped[Compra] = relationship(back_populates="items")
    variante: Mapped["Variante"] = relationship()  # noqa: UP037


class DevolucionCompra(ConId, ConFechas, ConAutor, Base):
    """Mercancía que Everest le regresa al proveedor: sobrantes, colores errados, defectos."""

    __tablename__ = "devoluciones_compra"
    __table_args__ = (CheckConstraint("valor > 0", name="valor_positivo"),)

    numero: Mapped[str] = mapped_column(String(20), unique=True)
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    compra_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("compras.id"), index=True)
    proveedor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("terceros.id"), index=True)
    forma_reintegro: Mapped[FormaReintegro] = mapped_column(
        columna_enum(FormaReintegro, "forma_reintegro")
    )
    motivo: Mapped[str] = mapped_column(String(300))
    # Lo que reconoce el proveedor: el precio que se le pagó, sin el flete
    valor: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    # Lo que sale del inventario: el costo con flete. La diferencia es el flete perdido
    costo_inventario: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    # Si la compra se debía, la devolución rebaja primero esa deuda (RF-081)
    aplicado_a_deuda: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal(0), server_default="0"
    )

    items: Mapped[list["ItemDevolucionCompra"]] = relationship(  # noqa: UP037
        cascade="all, delete-orphan"
    )


class ItemDevolucionCompra(ConId, Base):
    __tablename__ = "items_devolucion_compra"
    __table_args__ = (CheckConstraint("cantidad > 0", name="cantidad_positiva"),)

    devolucion_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("devoluciones_compra.id", ondelete="CASCADE"), index=True
    )
    variante_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("variantes.id"))
    cantidad: Mapped[int]
    costo_unitario: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    costo_unitario_final: Mapped[Decimal] = mapped_column(Numeric(14, 2))


class MovimientoSaldoProveedor(ConId, Base):
    """Cuenta corriente del saldo a favor con cada proveedor.

    El saldo es la suma de los valores: los abonos son positivos y los usos negativos.
    Igual que el inventario, no se guarda en una columna que se pueda desincronizar.
    """

    __tablename__ = "movimientos_saldo_proveedor"
    __table_args__ = (
        CheckConstraint("valor <> 0", name="valor_no_cero"),
        Index("ix_saldo_proveedor_fecha", "proveedor_id", "fecha"),
    )

    proveedor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("terceros.id"))
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    tipo: Mapped[TipoMovimientoSaldo] = mapped_column(
        columna_enum(TipoMovimientoSaldo, "tipo_movimiento_saldo")
    )
    valor: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    documento_tipo: Mapped[str] = mapped_column(String(20))
    documento_id: Mapped[uuid.UUID]
    creado_por: Mapped[uuid.UUID | None]
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class EstadoCuentaPorPagar(StrEnum):
    PENDIENTE = "PENDIENTE"
    PAGADA = "PAGADA"
    ANULADA = "ANULADA"


class CuentaPorPagar(ConId, ConFechas, Base):
    """Lo que se le debe a un proveedor por una compra a crédito (RF-081).

    Una por compra: los proveedores cobran factura por factura, no un saldo general.
    """

    __tablename__ = "cuentas_por_pagar"
    __table_args__ = (
        CheckConstraint("saldo BETWEEN 0 AND valor_inicial", name="saldo_valido"),
        Index("ix_cuentas_por_pagar_pendientes", "estado", "fecha_vencimiento"),
    )

    compra_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("compras.id"), unique=True)
    proveedor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("terceros.id"), index=True)
    valor_inicial: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    saldo: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    fecha_vencimiento: Mapped[date] = mapped_column(Date)
    estado: Mapped[EstadoCuentaPorPagar] = mapped_column(
        columna_enum(EstadoCuentaPorPagar, "estado_cuenta_por_pagar"),
        default=EstadoCuentaPorPagar.PENDIENTE,
    )

    compra: Mapped[Compra] = relationship()
    proveedor: Mapped["Tercero"] = relationship()  # noqa: UP037


class PagoProveedor(ConId, Base):
    """Un pago a una cuenta por pagar. No se borra: se anula con motivo y queda la huella."""

    __tablename__ = "pagos_proveedor"
    __table_args__ = (CheckConstraint("valor > 0", name="valor_positivo"),)

    numero: Mapped[str] = mapped_column(String(20), unique=True)
    cuenta_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cuentas_por_pagar.id"), index=True)
    proveedor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("terceros.id"), index=True)
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    valor: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    medio_pago: Mapped[MedioPago] = mapped_column(columna_enum(MedioPago, "medio_pago_proveedor"))
    referencia: Mapped[str | None] = mapped_column(String(60))
    clave_idempotencia: Mapped[str] = mapped_column(String(64), unique=True)
    creado_por: Mapped[uuid.UUID | None]
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    anulado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    anulado_por: Mapped[uuid.UUID | None]
    motivo_anulacion: Mapped[str | None] = mapped_column(String(300))

    cuenta: Mapped[CuentaPorPagar] = relationship()
