import uuid
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from everest_api.core.modelo_base import Base, ConAutor, ConBorradoLogico, ConFechas, ConId
from everest_api.core.tipos import columna_enum
from everest_api.modulos.ventas.modelos import MedioPago


class GrupoGasto(StrEnum):
    """Los grupos de RF-078, para el estado de resultados."""

    OPERATIVO = "OPERATIVO"
    ADMINISTRATIVO = "ADMINISTRATIVO"
    MARKETING = "MARKETING"
    FINANCIERO = "FINANCIERO"
    EXTRAORDINARIO = "EXTRAORDINARIO"


class EstadoGasto(StrEnum):
    REGISTRADO = "REGISTRADO"
    ANULADO = "ANULADO"


class CategoriaGasto(ConId, ConBorradoLogico, Base):
    __tablename__ = "categorias_gasto"

    nombre: Mapped[str] = mapped_column(String(60), unique=True)
    grupo: Mapped[GrupoGasto] = mapped_column(columna_enum(GrupoGasto, "grupo_gasto"))


class GastoFijo(ConId, ConFechas, ConAutor, ConBorradoLogico, Base):
    """Lo que se paga todos los meses: el sistema avisa si llega la fecha y no se registró."""

    __tablename__ = "gastos_fijos"
    __table_args__ = (
        CheckConstraint("valor > 0", name="valor_positivo"),
        # Hasta el 28 para que exista en todos los meses, febrero incluido
        CheckConstraint("dia_del_mes BETWEEN 1 AND 28", name="dia_valido"),
    )

    descripcion: Mapped[str] = mapped_column(String(150))
    categoria_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categorias_gasto.id"))
    beneficiario: Mapped[str | None] = mapped_column(String(120))
    valor: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    dia_del_mes: Mapped[int]
    medio_pago: Mapped[MedioPago] = mapped_column(columna_enum(MedioPago, "medio_pago"))

    categoria: Mapped[CategoriaGasto] = relationship(lazy="selectin")


class Gasto(ConId, ConFechas, ConAutor, Base):
    """Un gasto registrado no se borra: se anula con su motivo."""

    __tablename__ = "gastos"
    __table_args__ = (
        CheckConstraint("valor > 0", name="valor_positivo"),
        Index("ix_gastos_fecha", "fecha"),
    )

    numero: Mapped[str] = mapped_column(String(20), unique=True)
    fecha: Mapped[date] = mapped_column(Date)
    categoria_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categorias_gasto.id"), index=True)
    sede_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sedes.id"))
    descripcion: Mapped[str] = mapped_column(String(200))
    beneficiario: Mapped[str | None] = mapped_column(String(120))
    medio_pago: Mapped[MedioPago] = mapped_column(columna_enum(MedioPago, "medio_pago"))
    valor: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    gasto_fijo_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("gastos_fijos.id"))
    estado: Mapped[EstadoGasto] = mapped_column(
        columna_enum(EstadoGasto, "estado_gasto"), default=EstadoGasto.REGISTRADO
    )
    anulado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    anulado_por: Mapped[uuid.UUID | None]
    motivo_anulacion: Mapped[str | None] = mapped_column(String(300))

    categoria: Mapped[CategoriaGasto] = relationship(lazy="selectin")


class PresupuestoGasto(ConId, Base):
    __tablename__ = "presupuestos_gasto"
    __table_args__ = (
        UniqueConstraint("categoria_id", "mes"),
        CheckConstraint("valor >= 0", name="valor_no_negativo"),
        # El mes se guarda como su primer día
        CheckConstraint("extract(day from mes) = 1", name="primer_dia_del_mes"),
    )

    categoria_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categorias_gasto.id"))
    mes: Mapped[date] = mapped_column(Date)
    valor: Mapped[Decimal] = mapped_column(Numeric(14, 2))
