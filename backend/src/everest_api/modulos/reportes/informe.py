"""Un informe es datos, no un archivo: se arma una vez y de ahí salen el PDF y el Excel.

Así los dos formatos nunca dicen cosas distintas, y agregar un informe es escribir solo
la consulta.
"""

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

type Valor = str | int | Decimal | date | datetime | None


class Tipo(StrEnum):
    TEXTO = "TEXTO"
    PESOS = "PESOS"
    ENTERO = "ENTERO"
    PORCENTAJE = "PORCENTAJE"
    FECHA = "FECHA"
    FECHA_HORA = "FECHA_HORA"


@dataclass(frozen=True)
class Columna:
    nombre: str
    tipo: Tipo = Tipo.TEXTO
    ancho: int = 1  # relativo: el PDF reparte el ancho de la hoja según estos pesos
    sumar: bool = False  # el total va al pie (en Excel, como fórmula)


@dataclass
class Hoja:
    titulo: str
    columnas: list[Columna]
    filas: list[list[Valor]] = field(default_factory=list)


@dataclass
class Informe:
    codigo: str
    titulo: str
    periodo: str
    resumen: list[tuple[str, Valor, Tipo]] = field(default_factory=list)
    hojas: list[Hoja] = field(default_factory=list)
    nota: str | None = None
