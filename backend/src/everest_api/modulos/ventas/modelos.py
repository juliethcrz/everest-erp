import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from everest_api.core.modelo_base import Base, ConAutor, ConFechas, ConId
from everest_api.core.tipos import columna_enum
from everest_api.modulos.terceros.modelos import TipoDocumento


class FormaPago(StrEnum):
    CONTADO = "CONTADO"
    CREDITO = "CREDITO"


class MedioPago(StrEnum):
    EFECTIVO = "EFECTIVO"
    NEQUI = "NEQUI"
    DAVIPLATA = "DAVIPLATA"
    TRANSFERENCIA = "TRANSFERENCIA"
    TARJETA = "TARJETA"


class EstadoVenta(StrEnum):
    CONFIRMADA = "CONFIRMADA"
    ANULADA = "ANULADA"


class Venta(ConId, ConFechas, ConAutor, Base):
    __tablename__ = "ventas"
    __table_args__ = (
        CheckConstraint("total >= 0", name="total_no_negativo"),
        CheckConstraint("descuento >= 0", name="descuento_no_negativo"),
        # Una venta de contado lleva medio de pago; una a crédito, no
        CheckConstraint(
            "(forma_pago = 'CONTADO' AND medio_pago IS NOT NULL) "
            "OR (forma_pago = 'CREDITO' AND medio_pago IS NULL)",
            name="medio_pago_segun_forma",
        ),
        Index("ix_ventas_cliente_fecha", "cliente_id", "fecha"),
    )

    numero: Mapped[str] = mapped_column(String(20), unique=True)
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    cliente_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("terceros.id"))
    sede_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sedes.id"))
    forma_pago: Mapped[FormaPago] = mapped_column(columna_enum(FormaPago, "forma_pago"))
    medio_pago: Mapped[MedioPago | None] = mapped_column(columna_enum(MedioPago, "medio_pago"))
    estado: Mapped[EstadoVenta] = mapped_column(
        columna_enum(EstadoVenta, "estado_venta"), default=EstadoVenta.CONFIRMADA
    )
    subtotal: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    descuento: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    iva: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    total: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    costo_total: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    # Un reintento con la misma clave devuelve la venta original en lugar de duplicarla
    clave_idempotencia: Mapped[str] = mapped_column(String(64), unique=True)

    # Copia de los datos del cliente al momento de vender, como exigirá la factura (ADR 010)
    cliente_tipo_documento: Mapped[TipoDocumento] = mapped_column(
        columna_enum(TipoDocumento, "tipo_documento")
    )
    cliente_numero_documento: Mapped[str | None] = mapped_column(String(20))
    cliente_nombre: Mapped[str] = mapped_column(String(150))

    observaciones: Mapped[str | None] = mapped_column(String(500))
    anulada_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    anulada_por: Mapped[uuid.UUID | None]
    motivo_anulacion: Mapped[str | None] = mapped_column(String(300))

    items: Mapped[list["ItemVenta"]] = relationship(  # noqa: UP037
        back_populates="venta", cascade="all, delete-orphan"
    )


class ItemVenta(ConId, Base):
    __tablename__ = "items_venta"
    __table_args__ = (
        CheckConstraint("cantidad > 0", name="cantidad_positiva"),
        CheckConstraint("precio_unitario >= 0", name="precio_no_negativo"),
        CheckConstraint("descuento >= 0", name="descuento_no_negativo"),
    )

    venta_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ventas.id", ondelete="CASCADE"), index=True
    )
    variante_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("variantes.id"), index=True)
    sku: Mapped[str] = mapped_column(String(40))
    descripcion: Mapped[str] = mapped_column(String(200))
    cantidad: Mapped[int]
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    descuento: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    iva_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0"))
    iva_valor: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    total: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    # Costo según PEPS en el momento de la venta: base del margen real
    costo_total: Mapped[Decimal] = mapped_column(Numeric(14, 2))

    venta: Mapped[Venta] = relationship(back_populates="items")
