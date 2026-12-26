from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient

from everest_api.modulos.cartera.modelos import CuentaPorCobrar
from everest_api.modulos.catalogo.modelos import HistorialPrecio
from everest_api.modulos.estadisticas.periodo import sumar_meses
from everest_api.modulos.finanzas.resultado import BOGOTA
from everest_api.modulos.inteligencia import simuladores as sim
from everest_api.modulos.inteligencia.esquemas import Veredicto
from everest_api.modulos.inteligencia.recomendaciones import probabilidad_de_pago
from everest_api.modulos.inventario.modelos import Lote, Movimiento, TipoMovimiento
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


def test_clientes_necesarios_parte_la_meta() -> None:
    resultado = sim.clientes_necesarios(
        Decimal(8_000_000), Decimal(221_578), Decimal("1.65"), Decimal(24), Decimal(8_420_000)
    )

    assert resultado.ventas_necesarias == 37  # 8.000.000 / 221.578 = 36,1
    assert resultado.clientes_necesarios == 23  # 37 / 1,65
    assert resultado.ventas_por_dia == Decimal("1.5")
    assert resultado.veredicto == Veredicto.ALCANZABLE


@pytest.mark.parametrize(
    ("meta", "veredicto"),
    [(9_000_000, Veredicto.EXIGENTE), (12_000_000, Veredicto.FUERA_DE_ALCANCE)],
)
def test_una_meta_lejos_del_mejor_mes(meta: int, veredicto: Veredicto) -> None:
    resultado = sim.clientes_necesarios(
        Decimal(meta), Decimal(200_000), Decimal(1), Decimal(24), Decimal(8_000_000)
    )

    assert resultado.veredicto == veredicto


def test_mas_barato_pero_lento_no_conviene() -> None:
    resultado = sim.evaluacion_proveedor(
        Decimal(1_200_000), "Samytex", Decimal(8), 7, Decimal(7), Decimal(12), 18
    )

    assert resultado.actual.costo_con_flete == Decimal(1_296_000)
    assert resultado.otro.costo_con_flete == Decimal(1_249_920)  # 1.116.000 + 12 %
    assert resultado.actual.stock_de_seguridad == Decimal(280_000)  # 7 días de 40.000
    assert resultado.otro.stock_de_seguridad == Decimal(669_600)
    assert resultado.ahorro_mensual == Decimal(46_080)
    assert resultado.meses_para_recuperar == Decimal("8.5")
    assert resultado.veredicto == Veredicto.NO_VIABLE


def test_mas_barato_y_igual_de_rapido_conviene() -> None:
    resultado = sim.evaluacion_proveedor(
        Decimal(1_200_000), "Samytex", Decimal(8), 7, Decimal(7), Decimal(8), 7
    )

    assert resultado.veredicto == Veredicto.VIABLE


def test_cuanto_subir_cuando_sube_el_costo() -> None:
    resultado = sim.sensibilidad_costos(
        Decimal(10), Decimal("44.3"), Decimal(8_000_000), Decimal(1)
    )

    assert resultado.margen_nuevo_pct == Decimal("38.7")  # 1 - 0,557 * 1,1
    assert resultado.perdida_mensual == Decimal(445_600)  # 8.000.000 * 0,0557
    assert resultado.subir_para_misma_ganancia_pct == Decimal("5.6")
    assert resultado.subir_para_mismo_margen_pct == Decimal(10)


def test_cuota_de_banco_y_si_conviene_el_prestamo() -> None:
    resultado = sim.escenario_financiacion(Decimal(5_000_000), Decimal("2.5"), 12, Decimal("44.3"))

    assert resultado.cuota == Decimal(487_436)
    assert resultado.intereses == Decimal(849_232)
    # $5 millones al costo se venden en 5.000.000 / 0,557 y dejan el 44,3 % de eso
    assert resultado.utilidad_generada == Decimal(3_976_661)
    assert resultado.veredicto == Veredicto.VIABLE
    maximo = resultado.interes_maximo_pct
    assert maximo is not None
    # A ese interés, los intereses se comen justo lo que deja la mercancía
    intereses = sim.cuota_fija(Decimal(5_000_000), maximo, 12) * 12 - 5_000_000
    assert abs(intereses - resultado.utilidad_generada) < 10_000


def test_prestamo_sin_interes() -> None:
    assert sim.cuota_fija(Decimal(1_200_000), Decimal(0), 12) == Decimal(100_000)


def test_reactivacion_inactivos() -> None:
    resultado = sim.reactivacion_inactivos(14, 5, Decimal(79_200), Decimal("44.3"), Decimal(1))

    assert resultado.venden_al_mes == Decimal(396_000)
    assert resultado.ganancia_al_anio == Decimal(2_105_136)
    assert resultado.inversion_maxima == Decimal(631_541)


def test_no_vuelven_mas_de_las_que_hay() -> None:
    assert sim.reactivacion_inactivos(3, 10, Decimal(1), Decimal(1), Decimal(1)).vuelven == 3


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
    assert meses[hace_3.strftime("%Y-%m")]["motivo"].startswith("Primer mes de operación")
    assert hoy.strftime("%Y-%m") not in meses
    assert base["meses_usados"] == 2
    # Un mes normal: clientes sin temporada × compras por cliente × ticket, cada uno la
    # mediana de los meses usados
    vigente = {i["clave"]: Decimal(i["vigente"]) for i in base["impulsores"]}
    assert vigente["TICKET"] == 1_500_000
    assert vigente["FRECUENCIA"] == 1
    clientes = (1 / INDICES_TEXTILES[hace_2.month - 1] + 1 / INDICES_TEXTILES[hace_1.month - 1]) / 2
    assert vigente["CLIENTES"] == clientes.quantize(Decimal("0.1"))
    assert Decimal(base["base_mensual"]) == vigente["CLIENTES"] * 1_500_000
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
    meses = _get(cliente, cabecera, "/api/proyecciones/proyeccion")["meses"]

    assert guardado["caja_contada_el"] == datetime.now(BOGOTA).date().isoformat()
    assert base["caja_hoy"] == "2000000.00"
    assert len(meses) == 12
    assert meses[0]["mes"] == datetime.now(BOGOTA).strftime("%Y-%m")
    # Sin ventas ni gastos, la caja solo baja por el retiro
    assert meses[0]["caja_al_cierre"] == "800000.00"


def test_supuestos_fuera_de_rango(cliente: TestClient, encabezados: Encabezados) -> None:
    respuesta = cliente.patch(
        "/api/proyecciones/supuestos",
        json={"retiro_mensual": "-5"},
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
    assert datos["inactivos"] == 0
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
        cliente,
        encabezados(*DUENA),
        "/api/inteligencia/simuladores/cupos-credito?perfil=CONSERVADOR",
    )

    nubia, luz = cupos
    assert (nubia["nombre"], nubia["paga_en_dias"]) == ("Nubia Sorely", 8)
    # Compra $300.000 al mes, paga rápido (2 meses) y es prudente (0,6): $360.000
    assert nubia["cupo_sugerido"] == "360000"
    assert luz["razon"].startswith("Sin historial crediticio")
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
        cliente,
        encabezados(*DUENA),
        "/api/inteligencia/simuladores/quiebre-inventario?unidades_extra=5",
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
        cliente,
        encabezados(*DUENA),
        "/api/inteligencia/simuladores/capacidad-retiro?retiro_mensual=1000000",
    )

    assert datos["falta_contar_caja"] is True
    assert datos["caja_al_cerrar"] is None
    assert datos["meses_que_no_alcanzan"] == 12


# --- Qué hacer esta semana -------------------------------------------------------


def _deuda(negocio: Negocio, nombre: str, valor: int, vencida_hace: int, **extra: Any) -> None:
    tienda = negocio.tienda
    cliente = tienda.cliente(nombre, **extra)
    venta = negocio.vender(
        cliente, [Linea(negocio.cobija, valor, valor // 3)], vencida_hace + 30, True
    )
    tienda.sesion.add(
        CuentaPorCobrar(
            venta_id=venta.id,
            cliente_id=cliente.id,
            valor_inicial=Decimal(valor),
            saldo=Decimal(valor),
            fecha_vencimiento=datetime.now(BOGOTA).date() - timedelta(days=vencida_hace),
        )
    )
    tienda.sesion.flush()


def test_a_quien_cobrar_primero(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    _deuda(negocio, "Poca y reciente", 100000, 5, celular="3001112233")
    _deuda(negocio, "Mucha y vieja", 400000, 60)
    cabecera = encabezados(*DUENA)

    lista = _get(cliente, cabecera, "/api/inteligencia/cobro-prioritario")
    panel = _get(cliente, cabecera, "/api/inteligencia/recomendaciones")

    assert [c["nombre"] for c in lista] == ["Mucha y vieja", "Poca y reciente"]
    assert lista[0]["dias_de_mora"] == 60
    assert lista[0]["url_whatsapp"] is None  # sin celular no hay botón
    assert lista[1]["url_whatsapp"].startswith("https://wa.me/573001112233")
    cobrar = panel[0]
    assert (cobrar["tipo"], cobrar["prioridad"]) == ("COBRAR", "ALTA")
    assert cobrar["titulo"] == "Cartera vencida: 2 clientes con saldo en mora"
    assert cobrar["impacto"] == "500000.00"


def test_cliente_que_se_enfria_con_mensaje_listo(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    fiel = negocio.tienda.cliente("Yolanda Ramírez", celular="3105556677")
    for dias in (100, 80, 60):  # volvía cada 20 días y lleva 60 sin venir
        negocio.vender(fiel, [Linea(negocio.cobija, 95000, 30000)], dias)
    puntual = negocio.tienda.cliente("Susana Rincón")
    for dias in (40, 20, 5):
        negocio.vender(puntual, [Linea(negocio.cobija, 95000, 30000)], dias)

    lista = _get(cliente, encabezados(*DUENA), "/api/inteligencia/clientes-inactivos")

    assert [c["nombre"] for c in lista] == ["Yolanda Ramírez"]
    yolanda = lista[0]
    assert (yolanda["suele_volver_cada"], yolanda["dias_sin_comprar"]) == (20, 60)
    assert yolanda["mensaje"].startswith("Hola Yolanda")
    assert yolanda["url_whatsapp"].startswith("https://wa.me/573105556677?text=Hola%20Yolanda")


def test_efecto_de_un_cambio_de_precio(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    ahora = datetime.now(UTC)
    negocio.tienda.sesion.add(
        HistorialPrecio(
            variante_id=negocio.cobija.id,
            precio_anterior=Decimal(92000),
            precio_nuevo=Decimal(95000),
            responsable_nombre="Lidia",
            fecha=ahora - timedelta(days=90),
        )
    )
    marta = negocio.tienda.cliente()
    negocio.vender(marta, [Linea(negocio.cobija, 184000, 60000, cantidad=2)], 120)
    negocio.vender(marta, [Linea(negocio.cobija, 380000, 120000, cantidad=4)], 60)
    cabecera = encabezados(*DUENA)

    cambios = _get(cliente, cabecera, "/api/inteligencia/cambios-de-precio")
    panel = _get(cliente, cabecera, "/api/inteligencia/recomendaciones")

    cambio = cambios[0]
    assert cambio["cambio_pct"] == "3.3"
    assert (cambio["unidades_mes_antes"], cambio["unidades_mes_despues"]) == ("1", "2")
    assert cambio["efecto"] == "MARGEN_SIN_APROVECHAR"
    assert "ESPACIO_PARA_SUBIR" in {r["tipo"] for r in panel}


def test_precio_bajo_el_objetivo_e_inventario_inmovilizado(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    negocio.tienda.sesion.add(
        Lote(
            variante_id=negocio.cobija.id,
            sede_id=negocio.tienda.sede.id,
            fecha_entrada=datetime.now(UTC) - timedelta(days=120),
            costo_unitario=Decimal(80000),
            cantidad_inicial=4,
            cantidad_disponible=4,
            origen_tipo="COMPRA",
        )
    )
    negocio.tienda.sesion.flush()

    panel = {
        r["tipo"]: r
        for r in _get(cliente, encabezados(*DUENA), "/api/inteligencia/recomendaciones")
    }

    # $95.000 con costo de $80.000 deja 15,8 %; para el 40 % debe valer 80.000 / 0,6
    assert "15.8 %" in panel["AJUSTE_DE_PRECIO"]["dato"]
    assert "$134.000" in panel["AJUSTE_DE_PRECIO"]["dato"]
    assert panel["PRODUCTO_ESTANCADO"]["impacto"] == "320000.00"
    assert panel["PRODUCTO_ESTANCADO"]["titulo"] == "Liquidar Cobija Burbuja"


def test_datos_incompletos_y_orden_del_panel(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    negocio.tienda.cliente("Sin municipio")
    _deuda(negocio, "Morosa", 100000, 10, municipio_codigo="15180")

    panel = _get(cliente, encabezados(*DUENA), "/api/inteligencia/recomendaciones")

    titulos = [r["titulo"] for r in panel if r["tipo"] == "DATOS_INCOMPLETOS"]
    assert "Completar 1 clientes sin municipio" in titulos
    assert any(t.endswith("productos sin stock mínimo") for t in titulos)
    prioridades = [r["prioridad"] for r in panel]
    orden = {"ALTA": 0, "MEDIA": 1, "BAJA": 2}
    assert prioridades == sorted(prioridades, key=orden.__getitem__)


def test_la_probabilidad_sale_de_lo_que_ya_pago(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    cumplida = negocio.tienda.cliente("Cumplida")
    # Pagó completa a los 10 días una deuda que vencía a los 30
    negocio.fiar(
        negocio.vender(cumplida, [Linea(negocio.cobija, 95000, 30000)], 100, True), 95000, 10
    )

    probabilidad = probabilidad_de_pago(negocio.tienda.sesion, [cumplida.id])

    # (1 a tiempo + 1,4 de prueba) / (1 pagada + 2 de prueba)
    assert probabilidad[cumplida.id] == Decimal("0.80")
