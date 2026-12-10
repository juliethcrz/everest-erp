"""Reúne todos los modelos para que Alembic los encuentre al generar migraciones."""

from everest_api.core.modelo_base import Base
from everest_api.modulos.catalogo import modelos as catalogo
from everest_api.modulos.nucleo import modelos as nucleo

__all__ = ["Base", "catalogo", "nucleo"]
