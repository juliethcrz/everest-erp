from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from everest_api.core.modelo_base import Base


class Departamento(Base):
    """Catálogo DIVIPOLA del DANE. La llave es el código oficial, no un id inventado."""

    __tablename__ = "departamentos"

    codigo: Mapped[str] = mapped_column(String(2), primary_key=True)
    nombre: Mapped[str] = mapped_column(String(80))


class Municipio(Base):
    __tablename__ = "municipios"

    codigo: Mapped[str] = mapped_column(String(5), primary_key=True)
    nombre: Mapped[str] = mapped_column(String(80), index=True)
    departamento_codigo: Mapped[str] = mapped_column(ForeignKey("departamentos.codigo"), index=True)
    # Punto dentro del municipio donde el mapa dibuja su marcador
    latitud: Mapped[Decimal] = mapped_column(Numeric(8, 5))
    longitud: Mapped[Decimal] = mapped_column(Numeric(8, 5))

    # Siempre se necesita junto al municipio («Chiscas, Boyacá»): se trae en la misma consulta
    departamento: Mapped[Departamento] = relationship(lazy="joined")
