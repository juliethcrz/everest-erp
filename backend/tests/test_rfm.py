import pytest

from everest_api.modulos.clientes.esquemas import SegmentoRFM
from everest_api.modulos.clientes.rfm import puntaje_fidelidad, segmentar


@pytest.mark.parametrize(
    ("dias", "compras", "esperado"),
    [
        (None, 0, SegmentoRFM.SIN_COMPRAS),
        (10, 5, SegmentoRFM.CAMPEONES),
        (60, 4, SegmentoRFM.CAMPEONES),
        (30, 2, SegmentoRFM.LEALES),
        (5, 1, SegmentoRFM.POTENCIALES),
        (61, 9, SegmentoRFM.EN_RIESGO),
        (180, 1, SegmentoRFM.EN_RIESGO),
        (181, 12, SegmentoRFM.PERDIDOS),
    ],
)
def test_segmentos(dias: int | None, compras: int, esperado: SegmentoRFM) -> None:
    assert segmentar(dias, compras) == esperado


def test_cliente_ideal_tiene_puntaje_completo() -> None:
    assert puntaje_fidelidad(0, 6, 1.0) == 100


def test_quien_paga_tarde_pierde_puntos() -> None:
    puntual = puntaje_fidelidad(10, 3, 1.0)
    moroso = puntaje_fidelidad(10, 3, 0.0)

    assert puntual is not None and moroso is not None
    assert puntual - moroso == 30


def test_sin_creditos_no_se_castiga_la_puntualidad() -> None:
    assert puntaje_fidelidad(10, 3, None) == puntaje_fidelidad(10, 3, 1.0)


def test_sin_compras_no_hay_puntaje() -> None:
    assert puntaje_fidelidad(None, 0, None) is None
