import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from everest_api.core.modelo_base import Base, ConAutor, ConFechas, ConId
from everest_api.core.tipos import columna_enum


class FormaPagoCompra(StrEnum):
    CONTADO = "CONTADO"
    CREDITO = "CREDITO"


class EstadoCompra(StrEnum):
    REGISTRADA = "REGISTRADA"
    ANULADA = "ANULADA"


class Compra(ConId, ConFechas, ConAutor, Base):
    __tablename__ = "compras"
    __table_args__ = (
        CheckConstraint("transporte >= 0", name="transporte_no_negativo"),
        CheckConstraint("total >= 0", name="total_no_negativo"),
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
    observaciones: Mapped[str | None] = mapped_column(String(500))

    items: Mapped[list["ItemCompra"]] = relationship(  # noqa: UP037
        back_populates="compra", cascade="all, delete-orphan"
    )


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

    compra: Mapped[Compra] = relationship(back_populates="items")
