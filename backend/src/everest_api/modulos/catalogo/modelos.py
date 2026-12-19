import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from everest_api.core.modelo_base import Base, ConAutor, ConBorradoLogico, ConFechas, ConId


class Categoria(ConId, ConFechas, ConBorradoLogico, Base):
    __tablename__ = "categorias"

    nombre: Mapped[str] = mapped_column(String(80), unique=True)
    prefijo: Mapped[str] = mapped_column(String(5), unique=True)


class Producto(ConId, ConFechas, ConAutor, ConBorradoLogico, Base):
    """Lo que se vende, sin talla ni color. Ej.: Sábanas Samytex 180 hilos."""

    __tablename__ = "productos"

    codigo: Mapped[str] = mapped_column(String(20), unique=True)
    nombre: Mapped[str] = mapped_column(String(150), index=True)
    descripcion: Mapped[str | None] = mapped_column(String(500))
    categoria_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categorias.id"), index=True)
    marca: Mapped[str | None] = mapped_column(String(60))
    # Se guarda desde la v1 para la facturación electrónica (ADR 010)
    iva_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0"))

    categoria: Mapped[Categoria] = relationship()
    # Variante se define más abajo, por eso va entre comillas
    variantes: Mapped[list["Variante"]] = relationship(back_populates="producto")  # noqa: UP037


class Variante(ConId, ConFechas, ConAutor, ConBorradoLogico, Base):
    """La unidad que realmente tiene stock y precio. Ej.: Azul / Doble."""

    __tablename__ = "variantes"
    __table_args__ = (
        CheckConstraint("precio_venta >= 0", name="precio_no_negativo"),
        CheckConstraint("stock_minimo >= 0", name="stock_minimo_no_negativo"),
    )

    producto_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("productos.id"), index=True)
    sku: Mapped[str] = mapped_column(String(40), unique=True)
    atributos: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    precio_venta: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    stock_minimo: Mapped[int] = mapped_column(default=0)

    producto: Mapped[Producto] = relationship(back_populates="variantes")


class HistorialPrecio(ConId, Base):
    """Cada cambio del precio de lista, en su propia tabla (RF-032)."""

    __tablename__ = "historial_precios"
    __table_args__ = (Index("ix_historial_precios_variante", "variante_id", "fecha"),)

    variante_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("variantes.id"))
    precio_anterior: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    precio_nuevo: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    responsable_id: Mapped[uuid.UUID | None]
    responsable_nombre: Mapped[str] = mapped_column(String(120))
    # La hora la pone la aplicación: now() de PostgreSQL es la misma en toda una transacción,
    # y dos cambios seguidos quedarían empatados al ordenar
    fecha: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), server_default=func.now()
    )
