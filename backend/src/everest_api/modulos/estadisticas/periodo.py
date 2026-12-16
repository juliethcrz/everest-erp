"""El período que se mira en Estadísticas y contra qué se compara.

Abre en el mes en curso y permite ir a cualquier mes cerrado. La comparación es siempre
justa: un mes que va por el día 15 se compara con los primeros 15 días del mes anterior,
no con el mes completo, que tuvo el doble de días para vender.
"""

import calendar
import re
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from everest_api.core.errores import ErrorDeNegocio
from everest_api.modulos.finanzas.resultado import BOGOTA, Periodo
from everest_api.modulos.tablero.servicio import hoy
from everest_api.modulos.ventas.modelos import EstadoVenta, Venta

NOMBRES_MES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]  # fmt: skip
FORMATO_MES = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


class Vista(StrEnum):
    MES = "MES"
    TRIMESTRE = "TRIMESTRE"
    ANIO = "ANIO"
    TODO = "TODO"


@dataclass(frozen=True)
class Rango:
    vista: Vista
    periodo: Periodo
    comparable: Periodo | None
    en_curso: bool
    etiqueta: str


def sumar_meses(dia: date, meses: int) -> date:
    """El mismo día n meses después; el 31 de marzo menos un mes es el 28 de febrero."""
    indice = dia.year * 12 + dia.month - 1 + meses
    anio, mes = divmod(indice, 12)
    ultimo = calendar.monthrange(anio, mes + 1)[1]
    return date(anio, mes + 1, min(dia.day, ultimo))


def _recortar(periodo: Periodo, dia: date) -> Periodo:
    return Periodo(periodo.desde, min(periodo.hasta, dia))


def _desplazar(periodo: Periodo, meses: int) -> Periodo:
    return Periodo(sumar_meses(periodo.desde, meses), sumar_meses(periodo.hasta, meses))


def primera_venta(sesion: Session) -> date | None:
    fecha = sesion.scalar(
        select(func.min(Venta.fecha)).where(Venta.estado == EstadoVenta.CONFIRMADA)
    )
    return None if fecha is None else fecha.astimezone(BOGOTA).date()


def mes_ancla(mes: str | None) -> date:
    """El primer día del mes pedido, o del mes en curso si no se pide ninguno."""
    dia = hoy()
    if mes is None:
        return dia.replace(day=1)
    if not FORMATO_MES.match(mes):
        raise ErrorDeNegocio("El mes debe tener la forma AAAA-MM, por ejemplo 2026-11")
    ancla = date(int(mes[:4]), int(mes[5:]), 1)
    if ancla > dia:
        raise ErrorDeNegocio("No hay estadísticas de un mes que todavía no empieza")
    return ancla


def resolver(sesion: Session, vista: Vista, mes: str | None) -> Rango:
    dia = hoy()
    ancla = mes_ancla(mes)

    if vista == Vista.TODO:
        desde = primera_venta(sesion) or dia
        return Rango(vista, Periodo(desde, dia), None, True, "Toda la historia")

    if vista == Vista.MES:
        completo = Periodo.mes(ancla.year, ancla.month)
        meses = 1
        etiqueta = f"{NOMBRES_MES[ancla.month - 1].capitalize()} de {ancla.year}"
    elif vista == Vista.TRIMESTRE:
        inicio = ancla.replace(month=(ancla.month - 1) // 3 * 3 + 1)
        completo = Periodo(inicio, date.fromordinal(sumar_meses(inicio, 3).toordinal() - 1))
        meses = 3
        etiqueta = f"Trimestre {(ancla.month - 1) // 3 + 1} de {ancla.year}"
    else:
        completo = Periodo(date(ancla.year, 1, 1), date(ancla.year, 12, 31))
        meses = 12
        etiqueta = str(ancla.year)

    en_curso = completo.desde <= dia <= completo.hasta
    periodo = _recortar(completo, dia)
    anterior = _desplazar(completo, -meses)
    if en_curso:
        # El mismo tramo del período anterior, sin pasarse de su último día
        dias = (periodo.hasta - periodo.desde).days
        tramo_hasta = date.fromordinal(anterior.desde.toordinal() + dias)
        anterior = _recortar(anterior, tramo_hasta)
        etiqueta += " (en curso)"
    return Rango(vista, periodo, anterior, en_curso, etiqueta)


def meses_disponibles(sesion: Session) -> list[str]:
    """Del más reciente al más antiguo, desde el mes de la primera venta."""
    actual = hoy().replace(day=1)
    desde = (primera_venta(sesion) or actual).replace(day=1)
    meses = []
    while actual >= desde:
        meses.append(actual.strftime("%Y-%m"))
        actual = sumar_meses(actual, -1)
    return meses
