import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from everest_api.core.modelo_base import Base, ConId
from everest_api.core.tipos import columna_enum


class TipoMovimiento(StrEnum):
    ENTRADA_COMPRA = "ENTRADA_COMPRA"
    ENTRADA_AJUSTE = "ENTRADA_AJUSTE"
    ENTRADA_SALDO_INICIAL = "ENTRADA_SALDO_INICIAL"
    ENTRADA_ANULACION_VENTA = "ENTRADA_ANULACION_VENTA"
    ENTRADA_DEVOLUCION_VENTA = "ENTRADA_DEVOLUCION_VENTA"
    SALIDA_VENTA = "SALIDA_VENTA"
    SALIDA_AJUSTE = "SALIDA_AJUSTE"
    SALIDA_ANULACION_COMPRA = "SALIDA_ANULACION_COMPRA"
    SALIDA_DEVOLUCION_PROVEEDOR = "SALIDA_DEVOLUCION_PROVEEDOR"


class Lote(ConId, Base):
    """Cada entrada de mercancía con su costo. PEPS consume primero el lote más antiguo."""

    __tablename__ = "lotes"
    __table_args__ = (
        # La base de datos impide el stock negativo aunque el código falle
        CheckConstraint("cantidad_disponible >= 0", name="disponible_no_negativo"),
        CheckConstraint("cantidad_disponible <= cantidad_inicial", name="disponible_no_excede"),
        CheckConstraint("cantidad_inicial > 0", name="inicial_positiva"),
        CheckConstraint("costo_unitario >= 0", name="costo_no_negativo"),
        Index("ix_lotes_peps", "variante_id", "sede_id", "fecha_entrada"),
    )

    variante_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("variantes.id"))
    sede_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sedes.id"))
    fecha_entrada: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    costo_unitario: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    cantidad_inicial: Mapped[int]
    cantidad_disponible: Mapped[int]
    origen_tipo: Mapped[str] = mapped_column(String(20))
    origen_id: Mapped[uuid.UUID | None]
    creado_por: Mapped[uuid.UUID | None]
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Movimiento(ConId, Base):
    """El kardex: cada entrada o salida de una variante en una sede."""

    __tablename__ = "movimientos_inventario"
    __table_args__ = (
        CheckConstraint("cantidad > 0", name="cantidad_positiva"),
        Index("ix_movimientos_variante_fecha", "variante_id", "sede_id", "fecha"),
        Index("ix_movimientos_documento", "documento_tipo", "documento_id"),
    )

    variante_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("variantes.id"))
    sede_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sedes.id"))
    tipo: Mapped[TipoMovimiento] = mapped_column(columna_enum(TipoMovimiento, "tipo_movimiento"))
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    cantidad: Mapped[int]
    costo_total: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    documento_tipo: Mapped[str | None] = mapped_column(String(20))
    documento_id: Mapped[uuid.UUID | None]
    observaciones: Mapped[str | None] = mapped_column(String(300))
    creado_por: Mapped[uuid.UUID | None]
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    lotes: Mapped[list["MovimientoLote"]] = relationship(  # noqa: UP037
        back_populates="movimiento", cascade="all, delete-orphan"
    )


class MovimientoLote(ConId, Base):
    """De qué lotes salió cada unidad: permite anular una venta devolviendo a los mismos lotes."""

    __tablename__ = "movimientos_lotes"
    __table_args__ = (CheckConstraint("cantidad > 0", name="cantidad_positiva"),)

    movimiento_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("movimientos_inventario.id", ondelete="CASCADE"), index=True
    )
    lote_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lotes.id"), index=True)
    cantidad: Mapped[int]
    costo_unitario: Mapped[Decimal] = mapped_column(Numeric(14, 2))

    movimiento: Mapped[Movimiento] = relationship(back_populates="lotes")
