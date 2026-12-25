import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from everest_api.core.modelo_base import Base


class CodigoModulo(StrEnum):
    CARTERA = "CARTERA"
    ANALITICA = "ANALITICA"
    PLANEACION = "PLANEACION"
    DOCUMENTOS = "DOCUMENTOS"
    INTELIGENCIA = "INTELIGENCIA"


DESCRIPCION_MODULOS: dict[CodigoModulo, tuple[str, str]] = {
    CodigoModulo.CARTERA: (
        "Cartera y tesorería",
        "Ventas a crédito, cuentas por cobrar, abonos y recordatorios de cobro",
    ),
    CodigoModulo.ANALITICA: (
        "Analítica comercial",
        "Estadísticas de ventas, productos, clientes y el mapa por municipio",
    ),
    CodigoModulo.PLANEACION: (
        "Planeación financiera",
        "Proyecciones, estados financieros y punto de equilibrio",
    ),
    CodigoModulo.DOCUMENTOS: (
        "Documentos y comunicación",
        "Comprobantes en PDF y mensajes listos para WhatsApp",
    ),
    CodigoModulo.INTELIGENCIA: (
        "Inteligencia de negocio",
        "Simuladores y recomendaciones para decidir",
    ),
}


class Modulo(Base):
    """Un módulo apagado no aparece en el menú ni recibe datos nuevos (RF-004).

    Sin fila, el módulo cuenta como encendido: así una instalación nueva trae todo.
    """

    __tablename__ = "modulos"

    codigo: Mapped[str] = mapped_column(String(30), primary_key=True)
    activo: Mapped[bool] = mapped_column(default=True)
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    actualizado_por: Mapped[uuid.UUID | None]
