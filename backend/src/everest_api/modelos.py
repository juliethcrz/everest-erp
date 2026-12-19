"""Reúne todos los modelos para que Alembic los encuentre al generar migraciones."""

from everest_api.core.modelo_base import Base
from everest_api.modulos.adjuntos import modelos as adjuntos
from everest_api.modulos.cartera import modelos as cartera
from everest_api.modulos.catalogo import modelos as catalogo
from everest_api.modulos.compras import modelos as compras
from everest_api.modulos.gastos import modelos as gastos
from everest_api.modulos.inventario import modelos as inventario
from everest_api.modulos.nucleo import modelos as nucleo
from everest_api.modulos.proyecciones import modelos as proyecciones
from everest_api.modulos.reportes import modelos as reportes
from everest_api.modulos.sistema import modelos as sistema
from everest_api.modulos.terceros import modelos as terceros
from everest_api.modulos.territorio import modelos as territorio
from everest_api.modulos.ventas import modelos as ventas

__all__ = [
    "Base",
    "adjuntos",
    "cartera",
    "catalogo",
    "compras",
    "gastos",
    "inventario",
    "nucleo",
    "proyecciones",
    "reportes",
    "sistema",
    "terceros",
    "territorio",
    "ventas",
]
