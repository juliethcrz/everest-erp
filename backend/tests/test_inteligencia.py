from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient

from everest_api.modulos.estadisticas.periodo import sumar_meses
from everest_api.modulos.finanzas.resultado import BOGOTA
from everest_api.modulos.inteligencia import simuladores as sim
from everest_api.modulos.inteligencia.esquemas import Veredicto
from everest_api.modulos.inventario.modelos import Movimiento, TipoMovimiento
from everest_api.modulos.proyecciones.modelo import INDICES_TEXTILES
from tests.conftest import Encabezados
from tests.test_clientes import tienda as tienda  # noqa: F401  (fixture)
from tests.test_estadisticas import Linea, Negocio
from tests.test_estadisticas import negocio as negocio  # noqa: F401  (fixture)

DUENA = ("inteligencia.simular", "proyecciones.ver", "costos.ver")


def _get(cliente: TestClient, cabecera: dict[str, str], ruta: str) -> Any:
    respuesta = cliente.get(ruta, headers=cabecera)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def _hace_dias(dia: date) -> int:
    return (datetime.now(BOGOTA).date() - dia).days


# --- Las fórmulas, con cuentas hechas a mano ------------------------------------


def test_clientas_necesarias_parte_la_meta() -> None:
    resultado = sim.clientas_necesarias(
        Decimal(8_000_000), Decimal(221_578), Decimal("1.65"), Decimal(24), Decimal(8_420_000)
    )

    assert resultado.ventas_necesarias == 37  # 8.000.000 / 221.578 = 36,1
    assert resultado.clientas_necesarias == 23  # 37 / 1,65
    assert resultado.ventas_por_dia == Decimal("1.5")
    assert resultado.veredicto == Veredicto.ALCANZABLE


@pytest.mark.parametrize(
    ("meta", "veredicto"),
    [(9_000_000, Veredicto.EXIGENTE), (12_000_000, Veredicto.FUERA_DE_ALCANCE)],
)
def test_una_meta_lejos_del_mejor_mes(meta: int, veredicto: Veredicto) -> None:
    resultado = sim.clientas_necesarias(
        Decimal(meta), Decimal(200_000), Decimal(1), Decimal(24), Decimal(8_000_000)
    )

    assert resultado.veredicto == veredicto


def test_mas_barato_pero_lento_no_conviene() -> None:
    resultado = sim.comparar_proveedor(
        Decimal(1_200_000), "Samytex", Decimal(8), 7, Decimal(7), Decimal(12), 18
    )

    assert resultado.actual.costo_con_flete == Decimal(1_296_000)
    assert resultado.otro.costo_con_flete == Decimal(1_249_920)  # 1.116.000 + 12 %
    assert resultado.actual.stock_de_seguridad == Decimal(280_000)  # 7 días de 40.000
    assert resultado.otro.stock_de_seguridad == Decimal(669_600)
    assert resultado.ahorro_mensual == Decimal(46_080)
    assert resultado.meses_para_recuperar == Decimal("8.5")
    assert resultado.veredicto == Veredicto.NO_CONVIENE


def test_mas_barato_y_igual_de_rapido_conviene() -> None:
    resultado = sim.comparar_proveedor(
        Decimal(1_200_000), "Samytex", Decimal(8), 7, Decimal(7), Decimal(8), 7
    )

    assert resultado.veredicto == Veredicto.CONVIENE


def test_cuanto_subir_cuando_sube_el_costo() -> None:
    resultado = sim.suben_los_costos(Decimal(10), Decimal("44.3"), Decimal(8_000_000), Decimal(1))

    assert resultado.margen_nuevo_pct == Decimal("38.7")  # 1 - 0,557 * 1,1
    assert resultado.pierdes_al_mes == Decimal(445_600)  # 8.000.000 * 0,0557
    assert resultado.subir_para_misma_ganancia_pct == Decimal("5.6")
    assert resultado.subir_para_mismo_margen_pct == Decimal(10)


def test_cuota_de_banco_y_si_conviene_el_prestamo() -> None:
    resultado = sim.pedir_prestado(Decimal(5_000_000), Decimal("2.5"), 12, Decimal("44.3"))

    assert resultado.cuota == Decimal(487_436)
    assert resultado.intereses == Decimal(849_232)
    # $5 millones al costo se venden en 5.000.000 / 0,557 y dejan el 44,3 % de eso
    assert resultado.genera == Decimal(3_976_661)
    assert resultado.veredicto == Veredicto.CONVIENE
    maximo = resultado.interes_maximo_pct
    assert maximo is not None
    # A ese interés, los intereses se comen justo lo que deja la mercancía
    intereses = sim.cuota_fija(Decimal(5_000_000), maximo, 12) * 12 - 5_000_000
    assert abs(intereses - resultado.genera) < 10_000


def test_prestamo_sin_interes() -> None:
    assert sim.cuota_fija(Decimal(1_200_000), Decimal(0), 12) == Decimal(100_000)


def test_recuperar_dormidas() -> None:
    resultado = sim.recuperar_dormidas(14, 5, Decimal(79_200), Decimal("44.3"), Decimal(1))

    assert resultado.venden_al_mes == Decimal(396_000)
    assert resultado.ganancia_al_anio == Decimal(2_105_136)
    assert resultado.puedes_gastar_hasta == Decimal(631_541)


def test_no_vuelven_mas_de_las_que_hay() -> None:
    assert sim.recuperar_dormidas(3, 10, Decimal(1), Decimal(1), Decimal(1)).vuelven == 3


# --- El modelo compartido ------------------------------------------------------


def test_la_base_descarta_el_primer_mes_a_medias(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    marta = negocio.tienda.cliente()
    hoy = datetime.now(BOGOTA).date().replace(day=1)
    hace_3, hace_2, hace_1 = (sumar_meses(hoy, -k) for k in (3, 2, 1))
    negocio.vender(
        marta, [Linea(negocio.cobija, 400000, 200000)], _hace_dias(hace_3.replace(day=15))
    )
    negocio.vender(
        marta, [Linea(negocio.cobija, 1000000, 500000)], _hace_dias(hace_2.replace(day=10))
    )
    negocio.vender(
        marta, [Linea(negocio.cobija, 2000000, 1000000)], _hace_dias(hace_1.replace(day=10))
    )
    negocio.vender(marta, [Linea(negocio.cobija, 50000, 25000)])  # mes en curso: no cuenta

    base = _get(cliente, encabezados(*DUENA), "/api/proyecciones/base")

    meses = {m["mes"]: m for m in base["meses"]}
    assert meses[hace_3.strftime("%Y-%m")]["motivo"].startswith("Primer mes del sistema")
    assert hoy.strftime("%Y-%m") not in meses
    assert base["meses_usados"] == 2
    indices = INDICES_TEXTILES[hace_2.month - 1] + INDICES_TEXTILES[hace_1.month - 1]
    assert Decimal(base["base_mensual"]) == (Decimal(3_000_000) / indices).quantize(Decimal(1))
    assert base["margen_bruto_pct"] == "50.0"
    assert base["fuente_indices"] == "TEXTIL_PRECARGADO"
    assert base["suficiente"] is False


def test_caja_contada_y_proyeccion_de_doce_meses(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    cabecera = encabezados(*DUENA)
    guardado = cliente.patch(
        "/api/proyecciones/supuestos",
        json={"caja_contada": "2000000", "retiro_mensual": "1200000"},
        headers=cabecera,
    ).json()

    base = _get(cliente, cabecera, "/api/proyecciones/base")
    meses = _get(cliente, cabecera, "/api/proyecciones/escenarios/BASE")

    assert guardado["caja_contada_el"] == datetime.now(BOGOTA).date().isoformat()
    assert base["caja_hoy"] == "2000000.00"
    assert len(meses) == 12
    assert meses[0]["mes"] == datetime.now(BOGOTA).strftime("%Y-%m")
    # Sin ventas ni gastos, la caja solo baja por el retiro
    assert meses[0]["caja_al_cierre"] == "800000.00"


def test_supuestos_fuera_de_rango(cliente: TestClient, encabezados: Encabezados) -> None:
    respuesta = cliente.patch(
        "/api/proyecciones/supuestos",
        json={"crecimiento_base_pct": "50"},
        headers=encabezados(*DUENA),
    )

    assert respuesta.status_code == 422


# --- Los simuladores con datos reales --------------------------------------------


@pytest.mark.parametrize(
    "permisos", [("inteligencia.simular",), ("costos.ver",)], ids=["sin costos", "sin simular"]
)
def test_permisos(cliente: TestClient, encabezados: Encabezados, permisos: tuple[str, ...]) -> None:
    respuesta = cliente.get("/api/inteligencia/punto-de-partida", headers=encabezados(*permisos))

    assert respuesta.status_code == 403


def test_punto_de_partida_sin_historia(cliente: TestClient, encabezados: Encabezados) -> None:
    datos = _get(cliente, encabezados(*DUENA), "/api/inteligencia/punto-de-partida")

    assert datos["suficiente"] is False
    assert datos["dormidas"] == 0
    assert datos["proveedor"]["nombre"] is None
    assert datos["meta_mensual"] == "7000000.00"


def test_cupo_segun_como_paga(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    tienda = negocio.tienda
    puntual = tienda.cliente("Nubia Sorely")
    negocio.fiar(
        negocio.vender(puntual, [Linea(negocio.cobija, 300000, 90000)], 40, True), 300000, 8
    )
    tienda.cliente("Blanca Cely")
    de_contado = tienda.cliente("Luz Vargas")
    negocio.vender(de_contado, [Linea(negocio.cobija, 300000, 90000)], 40)

    cupos = _get(
        cliente, encabezados(*DUENA), "/api/inteligencia/simuladores/cupos?prudencia=PRUDENTE"
    )

    nubia, luz = cupos
    assert (nubia["nombre"], nubia["paga_en_dias"]) == ("Nubia Sorely", 8)
    # Compra $300.000 al mes, paga rápido (2 meses) y es prudente (0,6): $360.000
    assert nubia["cupo_sugerido"] == "360000"
    assert luz["razon"].startswith("Sin historial a crédito")
    assert luz["cupo_sugerido"] == "90000"  # 300.000 * 0,5 * 0,6


def test_lo_que_cuesta_estar_agotada(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    ahora = datetime.now(UTC)
    sede = negocio.tienda.sede.id
    negocio.tienda.sesion.add_all(
        [
            Movimiento(
                variante_id=negocio.cobija.id,
                sede_id=sede,
                tipo=TipoMovimiento.ENTRADA_COMPRA,
                fecha=ahora - timedelta(days=40),
                cantidad=10,
                costo_total=Decimal(300000),
            ),
            Movimiento(
                variante_id=negocio.cobija.id,
                sede_id=sede,
                tipo=TipoMovimiento.SALIDA_VENTA,
                fecha=ahora - timedelta(days=30),
                cantidad=10,
                costo_total=Decimal(300000),
            ),
        ]
    )
    negocio.vender(
        negocio.tienda.cliente(), [Linea(negocio.cobija, 950000, 300000, cantidad=10)], 30
    )

    agotada = _get(
        cliente, encabezados(*DUENA), "/api/inteligencia/simuladores/agotados?unidades_extra=5"
    )

    # Vendía una por día los 10 días que tuvo y lleva unos 30 días sin nada
    assert 30 <= agotada["dias_agotado"] <= 31
    producto = agotada["productos"][0]
    assert producto["sku"] == "COB-001-01"
    assert Decimal(producto["ventas_perdidas"]) == Decimal(95000) * producto["dias_agotado"]
    # 5 unidades más de mínimo cuestan 5 * $30.000 y habrían salvado 5 ventas de $65.000
    assert agotada["capital_extra"] == "150000"
    assert agotada["ganancia_recuperada"] == "325000"
    assert Decimal(agotada["ganancia_perdida"]) == Decimal(65000) * producto["dias_agotado"]


def test_retiro_sin_caja_contada(cliente: TestClient, encabezados: Encabezados) -> None:
    datos = _get(
        cliente, encabezados(*DUENA), "/api/inteligencia/simuladores/retiro?retiro_mensual=1000000"
    )

    assert datos["falta_contar_caja"] is True
    assert datos["caja_al_cerrar"] is None
    assert datos["meses_que_no_alcanzan"] == 12
