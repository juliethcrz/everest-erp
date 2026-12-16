from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from everest_api.core.modelo_base import Base, ConId


class SupuestosProyeccion(ConId, Base):
    """Lo que la dueña decide para proyectar: no sale de ningún otro dato del ERP.

    Tiene una sola fila. Lo que sí existe en otra pantalla (gastos fijos, margen, ventas)
    no se guarda aquí: se lee de donde vive, para que nunca haya dos versiones del mismo
    número.
    """

    __tablename__ = "supuestos_proyeccion"

    crecimiento_conservador_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal(0), server_default="0"
    )
    crecimiento_base_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("1.5"), server_default="1.5"
    )
    crecimiento_optimista_pct: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal(3), server_default="3"
    )
    retiro_mensual: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal(0), server_default="0"
    )
    reinversion_mensual: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal(0), server_default="0"
    )
    # Un gasto que todavía no existe, como el arriendo de un local en Tunja
    gastos_fijos_adicionales: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal(0), server_default="0"
    )
    # La caja se cuenta a mano una vez; desde ahí la lleva el ERP con lo que entra y sale
    caja_contada: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    caja_contada_el: Mapped[date | None] = mapped_column(Date)

    actualizado_por: Mapped[str | None] = mapped_column(String(120))
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
