"""Estadística del modelo, sin base de datos: se prueba con números a mano."""

import math
import statistics
from collections.abc import Sequence
from datetime import date

from everest_api.modulos.proyecciones.esquemas import Regresion

# Cuantil 0,90 de la t de Student por grados de libertad: con pocos meses el rango se
# abre, como debe ser. Más allá de 22 grados se usa el último valor de la tabla.
T_90 = (
    3.078, 1.886, 1.638, 1.533, 1.476, 1.440, 1.415, 1.397, 1.383, 1.372, 1.363,
    1.356, 1.350, 1.345, 1.341, 1.337, 1.333, 1.330, 1.328, 1.325, 1.323, 1.321,
)  # fmt: skip
MESES_MINIMOS = 3


def t_90(grados: int) -> float:
    return T_90[min(grados, len(T_90)) - 1]


def numero_de_mes(mes: date) -> int:
    return mes.year * 12 + mes.month - 1


def mediana(valores: Sequence[float]) -> float | None:
    return statistics.median(valores) if valores else None


def regresion(puntos: Sequence[tuple[date, float]]) -> Regresion | None:
    """Ajusta ln(venta sin temporada) = a + b·x por mínimos cuadrados.

    Necesita al menos 3 meses con venta: con 2 la recta pasa exacta por los puntos y no
    deja grados de libertad para medir el error.
    """
    validos = [(m, v) for m, v in puntos if v > 0]
    if len(validos) < MESES_MINIMOS:
        return None
    origen = numero_de_mes(validos[0][0])
    xs = [float(numero_de_mes(m) - origen) for m, _ in validos]
    ys = [math.log(v) for _, v in validos]
    n = len(xs)
    x_media = sum(xs) / n
    y_media = sum(ys) / n
    sxx = sum((x - x_media) ** 2 for x in xs)
    if sxx == 0:
        return None
    pendiente = sum((x - x_media) * (y - y_media) for x, y in zip(xs, ys, strict=True)) / sxx
    intercepto = y_media - pendiente * x_media
    residuos = [y - (intercepto + pendiente * x) for x, y in zip(xs, ys, strict=True)]
    error = math.sqrt(sum(r * r for r in residuos) / (n - 2))
    return Regresion(
        n=n,
        pendiente=pendiente,
        error_estandar=error,
        x_media=x_media,
        sxx=sxx,
        origen=origen,
        t=t_90(n - 2),
    )
