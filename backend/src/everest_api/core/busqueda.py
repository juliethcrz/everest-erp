"""Búsqueda que ignora tildes y mayúsculas: "bogota" encuentra "Bogotá"."""

import unicodedata

from sqlalchemy import ColumnElement, func
from sqlalchemy.sql.elements import SQLCoreOperations

_CON_TILDE = "áéíóúüàèìòùâêîôûñ"
_SIN_TILDE = "aeiouuaeiouaeioun"


def normalizar(texto: str) -> str:
    sin_marcas = unicodedata.normalize("NFD", texto.strip().lower())
    return "".join(c for c in sin_marcas if unicodedata.category(c) != "Mn")


def contiene(columna: SQLCoreOperations[str | None], texto: str) -> ColumnElement[bool]:
    # translate() es nativo de PostgreSQL: no depende de extensiones como unaccent, que
    # no todos los proveedores habilitan
    sin_tildes = func.translate(func.lower(columna), _CON_TILDE, _SIN_TILDE)
    return sin_tildes.like(f"%{normalizar(texto)}%")
