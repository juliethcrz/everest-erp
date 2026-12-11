from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import DateTime, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from everest_api.core.modelo_base import Base, ConAutor, ConBorradoLogico, ConFechas, ConId
from everest_api.core.tipos import columna_enum


class TipoDocumento(StrEnum):
    CC = "CC"
    CE = "CE"
    NIT = "NIT"
    PASAPORTE = "PASAPORTE"
    TI = "TI"
    SIN_IDENTIFICAR = "SIN_IDENTIFICAR"


class Segmento(StrEnum):
    NUEVO = "NUEVO"
    REGULAR = "REGULAR"
    FRECUENTE = "FRECUENTE"
    VIP = "VIP"
    EN_RIESGO = "EN_RIESGO"


class Tercero(ConId, ConFechas, ConAutor, ConBorradoLogico, Base):
    """Clientes y proveedores en una sola tabla: una misma persona puede ser ambas cosas."""

    __tablename__ = "terceros"
    __table_args__ = (UniqueConstraint("tipo_documento", "numero_documento"),)

    es_cliente: Mapped[bool] = mapped_column(default=False)
    es_proveedor: Mapped[bool] = mapped_column(default=False)
    tipo_documento: Mapped[TipoDocumento] = mapped_column(
        columna_enum(TipoDocumento, "tipo_documento"), default=TipoDocumento.SIN_IDENTIFICAR
    )
    numero_documento: Mapped[str | None] = mapped_column(String(20))
    nombre: Mapped[str] = mapped_column(String(150), index=True)
    telefono: Mapped[str | None] = mapped_column(String(30))
    correo: Mapped[str | None] = mapped_column(String(120))
    direccion: Mapped[str | None] = mapped_column(String(200))
    ciudad: Mapped[str | None] = mapped_column(String(80))

    # Datos de relación con el cliente (CRM)
    segmento: Mapped[Segmento] = mapped_column(
        columna_enum(Segmento, "segmento"), default=Segmento.NUEVO
    )
    canal_origen: Mapped[str | None] = mapped_column(String(40))
    notas: Mapped[str | None] = mapped_column(String(1000))

    # Ley 1581 de 2012: sin autorización no se usan sus datos para contactarlo
    autoriza_tratamiento_datos: Mapped[bool] = mapped_column(default=False)
    fecha_autorizacion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    cupo_credito: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    dias_credito: Mapped[int] = mapped_column(default=30)
