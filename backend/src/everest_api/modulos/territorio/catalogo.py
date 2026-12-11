"""Lectura de los archivos DIVIPOLA que acompañan al código."""

import csv
from pathlib import Path
from typing import Any

DATOS = Path(__file__).parent / "datos"


def _leer(archivo: str) -> list[dict[str, Any]]:
    with (DATOS / archivo).open(encoding="utf-8", newline="") as contenido:
        return list(csv.DictReader(contenido))


def departamentos() -> list[dict[str, Any]]:
    return _leer("departamentos.csv")


def municipios() -> list[dict[str, Any]]:
    return [
        {
            "codigo": fila["codigo"],
            "nombre": fila["nombre"],
            "departamento_codigo": fila["departamento"],
            "latitud": fila["latitud"],
            "longitud": fila["longitud"],
        }
        for fila in _leer("municipios.csv")
    ]
