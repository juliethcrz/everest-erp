"""Segmentación RFM: Recencia (hace cuánto compró), Frecuencia (cuántas veces) y Valor.

Las reglas son fijas y legibles a propósito. Con unas decenas de clientes, los cortes por
quintiles cambian de un mes a otro y nadie entendería por qué alguien dejó de ser
"campeón"; con umbrales claros, la dueña puede explicar cada segmento.
"""

from everest_api.modulos.clientes.esquemas import SegmentoRFM

DIAS_ACTIVO = 60
DIAS_PERDIDO = 180
COMPRAS_CAMPEON = 4
COMPRAS_PARA_PUNTAJE_MAXIMO = 6


def segmentar(dias_desde_ultima: int | None, compras_ultimo_anio: int) -> SegmentoRFM:
    if dias_desde_ultima is None:
        return SegmentoRFM.SIN_COMPRAS
    if dias_desde_ultima > DIAS_PERDIDO:
        return SegmentoRFM.PERDIDOS
    if dias_desde_ultima > DIAS_ACTIVO:
        return SegmentoRFM.EN_RIESGO
    if compras_ultimo_anio >= COMPRAS_CAMPEON:
        return SegmentoRFM.CAMPEONES
    if compras_ultimo_anio >= 2:
        return SegmentoRFM.LEALES
    return SegmentoRFM.POTENCIALES


def puntaje_fidelidad(
    dias_desde_ultima: int | None, compras_ultimo_anio: int, puntualidad: float | None
) -> int | None:
    """De 0 a 100: 40 % recencia, 30 % frecuencia y 30 % puntualidad en los pagos.

    Quien nunca ha comprado a crédito no pierde puntos por puntualidad.
    """
    if dias_desde_ultima is None:
        return None
    recencia = max(0.0, 1 - dias_desde_ultima / DIAS_PERDIDO)
    frecuencia = min(compras_ultimo_anio / COMPRAS_PARA_PUNTAJE_MAXIMO, 1.0)
    pagos = 1.0 if puntualidad is None else puntualidad
    return round(100 * (0.4 * recencia + 0.3 * frecuencia + 0.3 * pagos))
