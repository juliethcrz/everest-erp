import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, Index, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from everest_api.core.modelo_base import Base, ConAutor, ConBorradoLogico, ConFechas, ConId
from everest_api.core.tipos import columna_enum
from everest_api.modulos.territorio.modelos import Municipio


class TipoDocumento(StrEnum):
    CC = "CC"
    CE = "CE"
    NIT = "NIT"
    PASAPORTE = "PASAPORTE"
    TI = "TI"
    SIN_IDENTIFICAR = "SIN_IDENTIFICAR"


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
    # El celular con WhatsApp es el canal de contacto; puede repetirse entre clientes
    # (una mamá que compra para sus hijas comparte su número)
    celular: Mapped[str | None] = mapped_column(String(10), index=True)
    correo: Mapped[str | None] = mapped_column(String(120))
    direccion: Mapped[str | None] = mapped_column(String(200))
    # Municipio del catálogo DANE, nunca texto libre: es lo que alimenta el mapa
    municipio_codigo: Mapped[str | None] = mapped_column(
        ForeignKey("municipios.codigo"), index=True
    )

    # Datos de relación con el cliente (CRM). El segmento no se guarda: se calcula con
    # RFM a partir de sus compras, así nunca queda desactualizado
    canal_origen: Mapped[str | None] = mapped_column(String(40))

    # Ley 1581 de 2012: sin autorización no se usan sus datos para contactarlo
    autoriza_tratamiento_datos: Mapped[bool] = mapped_column(default=False)
    fecha_autorizacion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    cupo_credito: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    dias_credito: Mapped[int] = mapped_column(default=30)

    # En una consulta aparte y por lotes: un JOIN aquí impediría bloquear la fila del
    # tercero con FOR UPDATE (PostgreSQL no bloquea el lado opcional de un LEFT JOIN)
    municipio: Mapped[Municipio | None] = relationship(lazy="selectin")


class NotaTercero(ConId, Base):
    """Observaciones sobre un cliente o proveedor, cada una con su fecha y su autor."""

    __tablename__ = "notas_tercero"
    __table_args__ = (Index("ix_notas_tercero_fecha", "tercero_id", "creado_en"),)

    tercero_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("terceros.id", ondelete="CASCADE"))
    texto: Mapped[str] = mapped_column(String(1000))
    autor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("usuarios.id"))
    autor_nombre: Mapped[str] = mapped_column(String(120))
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
