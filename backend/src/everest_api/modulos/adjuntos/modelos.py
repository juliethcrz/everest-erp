import uuid
from enum import StrEnum

from sqlalchemy import BigInteger, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from everest_api.core.modelo_base import Base, ConAutor, ConBorradoLogico, ConFechas, ConId
from everest_api.core.tipos import columna_enum


class EntidadAdjunto(StrEnum):
    COMPRA = "COMPRA"
    GASTO = "GASTO"
    EMPRESA = "EMPRESA"
    # La versión del logo para fondos oscuros: el menú lateral y el modo oscuro
    LOGO_OSCURO = "LOGO_OSCURO"
    # Copia de los datos que se borraron al reiniciar el sistema (RF-068)
    RESPALDO = "RESPALDO"


class Adjunto(ConId, ConFechas, ConAutor, ConBorradoLogico, Base):
    """Un archivo ligado a una compra, un gasto o la empresa (el logo).

    El archivo vive en el almacén; aquí queda dónde está, qué es y su huella SHA-256 para
    comprobar después que nadie lo cambió. Eliminar solo lo desactiva: se puede restaurar.
    """

    __tablename__ = "adjuntos"
    __table_args__ = (Index("ix_adjuntos_entidad", "entidad", "entidad_id"),)

    entidad: Mapped[EntidadAdjunto] = mapped_column(columna_enum(EntidadAdjunto, "entidad_adjunto"))
    entidad_id: Mapped[uuid.UUID]
    nombre: Mapped[str] = mapped_column(String(150))
    tipo: Mapped[str] = mapped_column(String(40))
    tamano: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    clave: Mapped[str] = mapped_column(String(200), unique=True)
