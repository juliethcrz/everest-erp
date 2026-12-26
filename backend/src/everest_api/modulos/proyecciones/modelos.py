from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, Index, Numeric, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from everest_api.core.modelo_base import Base, ConId
from everest_api.core.tipos import columna_enum
from everest_api.modulos.proyecciones.esquemas import ClaveImpulsor


class SupuestosProyeccion(ConId, Base):
    """Lo que la administración decide: no sale de ningún otro dato del ERP.

    Tiene una sola fila. Lo que sí existe en otra pantalla (gastos fijos, margen, ventas)
    no se guarda aquí: se lee de donde vive, para que nunca haya dos versiones del mismo
    número.
    """

    __tablename__ = "supuestos_proyeccion"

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


class AjusteImpulsor(ConId, Base):
    """Un impulsor que la administración fija a mano, con su justificación.

    No se borra ni se edita: al restablecerlo o reemplazarlo se marca como retirado, así
    queda la historia completa de quién supuso qué y por qué.
    """

    __tablename__ = "ajustes_impulsor"
    __table_args__ = (
        Index(
            "ix_ajustes_impulsor_vigente",
            "impulsor",
            unique=True,
            postgresql_where=text("retirado_en IS NULL"),
        ),
    )

    impulsor: Mapped[ClaveImpulsor] = mapped_column(columna_enum(ClaveImpulsor, "clave_impulsor"))
    valor: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    justificacion: Mapped[str] = mapped_column(String(300))
    creado_por: Mapped[str] = mapped_column(String(120))
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    retirado_por: Mapped[str | None] = mapped_column(String(120))
    retirado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ProyeccionRegistrada(ConId, Base):
    """Lo que el modelo proyectó para un mes, fijado la primera vez que se consultó ese mes.

    Sirve para medir la precisión: al cerrar el mes se compara con lo vendido.
    """

    __tablename__ = "proyecciones_registradas"

    mes: Mapped[date] = mapped_column(Date, unique=True)
    ventas: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    conservador: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    optimista: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    con_ajustes: Mapped[bool] = mapped_column(Boolean)
    registrada_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
