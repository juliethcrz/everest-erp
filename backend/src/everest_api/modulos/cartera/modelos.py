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


class Abono(ConId, Base):
    __tablename__ = "abonos"
    __table_args__ = (CheckConstraint("valor > 0", name="valor_positivo"),)

    cuenta_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cuentas_por_cobrar.id"), index=True)
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    valor: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    medio_pago: Mapped[MedioPago] = mapped_column(columna_enum(MedioPago, "medio_pago"))
    referencia: Mapped[str | None] = mapped_column(String(60))
    clave_idempotencia: Mapped[str] = mapped_column(String(64), unique=True)
    creado_por: Mapped[uuid.UUID | None]
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    cuenta: Mapped[CuentaPorCobrar] = relationship(back_populates="abonos")
