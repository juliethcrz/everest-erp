import uuid
from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from everest_api.core.modelo_base import Base, ConId


class ReporteGenerado(ConId, Base):
    """Rastro de cada informe que sale del sistema: trae costos, márgenes y cartera.

    Solo se agregan filas. La migración instala un disparador en PostgreSQL que rechaza
    cualquier UPDATE o DELETE, así ni siquiera un error del código puede borrar el rastro.
    """

    __tablename__ = "reportes_generados"

    informe: Mapped[str] = mapped_column(String(40), index=True)
    periodo: Mapped[str] = mapped_column(String(7))
    formato: Mapped[str] = mapped_column(String(10))
    archivos: Mapped[int] = mapped_column(default=1)
    detalle: Mapped[str | None] = mapped_column(String(500))
    generado_por: Mapped[uuid.UUID | None]
    generado_por_correo: Mapped[str] = mapped_column(String(120))
    generado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    enviado_a: Mapped[str | None] = mapped_column(String(150))
