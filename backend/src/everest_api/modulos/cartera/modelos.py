import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from everest_api.core.modelo_base import Base, ConFechas, ConId
from everest_api.core.tipos import columna_enum
from everest_api.modulos.ventas.modelos import MedioPago


class EstadoCuenta(StrEnum):
    PENDIENTE = "PENDIENTE"
    PAGADA = "PAGADA"
    ANULADA = "ANULADA"


class CuentaPorCobrar(ConId, ConFechas, Base):
    """Lo que un cliente debe por una venta a crédito."""

    __tablename__ = "cuentas_por_cobrar"
    __table_args__ = (
        CheckConstraint("valor_inicial > 0", name="valor_positivo"),
        CheckConstraint("saldo >= 0 AND saldo <= valor_inicial", name="saldo_valido"),
        Index("ix_cuentas_cliente_estado", "cliente_id", "estado"),
    )

    venta_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ventas.id"), unique=True)
    cliente_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("terceros.id"))
    valor_inicial: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    saldo: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    fecha_vencimiento: Mapped[date] = mapped_column(Date, index=True)
    estado: Mapped[EstadoCuenta] = mapped_column(
        columna_enum(EstadoCuenta, "estado_cuenta"), default=EstadoCuenta.PENDIENTE
    )

    abonos: Mapped[list["Abono"]] = relationship(back_populates="cuenta")  # noqa: UP037


class ReciboPago(ConId, Base):
    """Un pago del cliente. Se reparte entre sus deudas, de la más antigua a la más nueva."""

    __tablename__ = "recibos_pago"
    __table_args__ = (
        CheckConstraint("valor > 0", name="valor_positivo"),
        Index("ix_recibos_cliente_fecha", "cliente_id", "fecha"),
    )

    numero: Mapped[str] = mapped_column(String(20), unique=True)
    cliente_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("terceros.id"))
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    valor: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    medio_pago: Mapped[MedioPago] = mapped_column(columna_enum(MedioPago, "medio_pago"))
    referencia: Mapped[str | None] = mapped_column(String(60))
    # Un reintento con la misma clave devuelve el recibo original: el pago no se duplica
    clave_idempotencia: Mapped[str] = mapped_column(String(64), unique=True)
    creado_por: Mapped[uuid.UUID | None]
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Un recibo eliminado se conserva tachado y se puede restaurar (RF-074)
    eliminado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    eliminado_por: Mapped[uuid.UUID | None]
    motivo_eliminacion: Mapped[str | None] = mapped_column(String(300))

    abonos: Mapped[list["Abono"]] = relationship(  # noqa: UP037
        back_populates="recibo", cascade="all, delete-orphan"
    )


class Abono(ConId, Base):
    """La parte de un recibo que se aplicó a una cuenta."""

    __tablename__ = "abonos"
    __table_args__ = (CheckConstraint("valor > 0", name="valor_positivo"),)

    recibo_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recibos_pago.id", ondelete="CASCADE"), index=True
    )
    cuenta_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cuentas_por_cobrar.id"), index=True)
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    valor: Mapped[Decimal] = mapped_column(Numeric(14, 2))

    cuenta: Mapped[CuentaPorCobrar] = relationship(back_populates="abonos")
    recibo: Mapped[ReciboPago] = relationship(back_populates="abonos")


class TipoMovimientoSaldoCliente(StrEnum):
    ABONO_DEVOLUCION = "ABONO_DEVOLUCION"
    USO_EN_VENTA = "USO_EN_VENTA"
    REINTEGRO_ANULACION = "REINTEGRO_ANULACION"


class MovimientoSaldoCliente(ConId, Base):
    """Saldo a favor del cliente: lo que queda de una devolución para usar en otra compra.

    Igual que con los proveedores, el saldo es la suma de los movimientos.
    """

    __tablename__ = "movimientos_saldo_cliente"
    __table_args__ = (
        CheckConstraint("valor <> 0", name="valor_no_cero"),
        Index("ix_saldo_cliente_fecha", "cliente_id", "fecha"),
    )

    cliente_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("terceros.id"))
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    tipo: Mapped[TipoMovimientoSaldoCliente] = mapped_column(
        columna_enum(TipoMovimientoSaldoCliente, "tipo_movimiento_saldo_cliente")
    )
    valor: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    documento_tipo: Mapped[str] = mapped_column(String(20))
    documento_id: Mapped[uuid.UUID]
    creado_por: Mapped[uuid.UUID | None]
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
