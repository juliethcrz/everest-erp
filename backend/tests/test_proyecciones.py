import math
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient

from everest_api.core.tipos import MedioPago
from everest_api.modulos.cartera.modelos import CuentaPorCobrar
from everest_api.modulos.estadisticas.periodo import sumar_meses
from everest_api.modulos.finanzas.resultado import BOGOTA
from everest_api.modulos.gastos.modelos import CategoriaGasto, Gasto, GastoFijo, GrupoGasto
from everest_api.modulos.inventario.modelos import Lote
from everest_api.modulos.proyecciones import estadistica
from everest_api.modulos.proyecciones.modelo import INDICES_TEXTILES
from tests.conftest import Encabezados
from tests.test_clientes import tienda as tienda  # noqa: F401  (fixture)
from tests.test_estadisticas import Linea, Negocio
from tests.test_estadisticas import negocio as negocio  # noqa: F401  (fixture)

DUENA = ("proyecciones.ver", "costos.ver")


def _get(cliente: TestClient, cabecera: dict[str, str], ruta: str) -> Any:
    respuesta = cliente.get(f"/api/proyecciones/{ruta}", headers=cabecera)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def _hace_dias(dia: date) -> int:
    return (datetime.now(BOGOTA).date() - dia).days


@pytest.fixture
def arriendo(negocio: Negocio) -> CategoriaGasto:
    categoria = CategoriaGasto(nombre="Arriendo", grupo=GrupoGasto.ADMINISTRATIVO)
    negocio.tienda.sesion.add(categoria)
    negocio.tienda.sesion.flush()
    return categoria


def test_estado_de_resultados_cuadra_al_peso(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio, arriendo: CategoriaGasto
) -> None:
    marta = negocio.tienda.cliente()
    negocio.vender(marta, [Linea(negocio.cobija, 80000, 50000, descuento=20000)], credito=True)
    negocio.fiar(
        negocio.vender(marta, [Linea(negocio.edredon, 100000, 60000)], credito=True), 40000, 0
    )
    negocio.tienda.sesion.add(
        Gasto(
            numero="GTO-000001",
            fecha=datetime.now(BOGOTA).date(),
            categoria_id=arriendo.id,
            sede_id=negocio.tienda.sede.id,
            descripcion="Arriendo del local",
            medio_pago=MedioPago.EFECTIVO,
            valor=Decimal(50000),
        )
    )
    negocio.tienda.sesion.flush()

    estados = _get(cliente, encabezados(*DUENA), "estado-de-resultados?meses=2")

    mes = estados["meses"][-1]
    assert mes["en_curso"] is True
    assert (mes["ingresos_brutos"], mes["descuentos"], mes["ingresos_netos"]) == (
        "200000.00",
        "20000",
        "180000.00",
    )
    assert Decimal(mes["ventas_de_contado"]) + Decimal(mes["ventas_a_credito"]) == 200000
    assert (mes["costo_de_ventas"], mes["utilidad_bruta"]) == ("110000.00", "70000.00")
    # El arriendo es administrativo: va en gastos de administración, no en ventas
    assert (mes["gastos_de_administracion"], mes["gastos_de_ventas"]) == ("50000.00", "0.00")
    assert (mes["utilidad_operacional"], mes["utilidad_antes_de_impuestos"]) == (
        "20000.00",
        "20000.00",
    )
    assert mes["gastos_por_categoria"] == [
        {"categoria": "Arriendo", "seccion": "ADMINISTRACION", "valor": "50000.00"}
    ]
    # Solo la segunda venta abrió cuenta: 100.000 menos el abono de 40.000
    assert mes["por_cobrar_al_cierre"] == "60000.00"
    assert estados["acumulado_del_anio"]["ingresos_netos"] == "180000.00"


def test_punto_de_equilibrio_repartido_por_temporada(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio, arriendo: CategoriaGasto
) -> None:
    marta = negocio.tienda.cliente()
    hoy = datetime.now(BOGOTA).date().replace(day=1)
    for k in (2, 1):  # dos meses cerrados, con margen del 50 %
        mes = sumar_meses(hoy, -k).replace(day=10)
        negocio.vender(marta, [Linea(negocio.cobija, 2000000, 1000000)], _hace_dias(mes))
    negocio.vender(
        marta,
        [Linea(negocio.cobija, 2000000, 1000000)],
        _hace_dias(sumar_meses(hoy, -3).replace(day=1)),
    )
    negocio.tienda.sesion.add(
        GastoFijo(
            descripcion="Arriendo",
            categoria_id=arriendo.id,
            valor=Decimal(1000000),
            dia_del_mes=5,
            medio_pago=MedioPago.TRANSFERENCIA,
        )
    )
    negocio.tienda.sesion.flush()

    punto = _get(cliente, encabezados(*DUENA), "punto-de-equilibrio")

    # $1.000.000 de gastos con un margen del 50 %: hay que vender $2.000.000 en un mes normal
    assert punto["punto_de_equilibrio"] == "2000000"
    minimos = [Decimal(m["punto_de_equilibrio"]) for m in punto["proximos_12"]]
    # Enero pide menos y diciembre más, pero el año suma lo mismo que 12 meses normales
    assert abs(sum(minimos, Decimal(0)) - 24_000_000) <= 12
    diciembre = next(m for m in punto["proximos_12"] if m["mes"].endswith("-12"))
    enero = next(m for m in punto["proximos_12"] if m["mes"].endswith("-01"))
    assert Decimal(diciembre["punto_de_equilibrio"]) > Decimal(enero["punto_de_equilibrio"]) * 2
    assert Decimal(diciembre["con_margen_de_seguridad"]) == (
        Decimal(diciembre["ventas_objetivo"]) * Decimal("1.1")
    ).quantize(Decimal(1))
    assert punto["meses_revisados"] == 3


def test_balance_con_caja_inventario_y_cartera(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    cabecera = encabezados(*DUENA)
    cliente.patch("/api/proyecciones/supuestos", json={"caja_contada": "2000000"}, headers=cabecera)
    negocio.tienda.sesion.add(
        Lote(
            variante_id=negocio.cobija.id,
            sede_id=negocio.tienda.sede.id,
            fecha_entrada=datetime.now(UTC),
            costo_unitario=Decimal(80000),
            cantidad_inicial=4,
            cantidad_disponible=4,
            origen_tipo="COMPRA",
        )
    )
    negocio.fiar(
        negocio.vender(negocio.tienda.cliente(), [Linea(negocio.cobija, 400000, 1)], credito=True),
        100000,
        0,
    )

    balance = _get(cliente, cabecera, "balance")

    activos = {a["nombre"]: a["valor"] for a in balance["activo_corriente"]}
    assert activos == {
        "Efectivo y equivalentes al efectivo": "2000000.00",
        "Deudores comerciales": "300000.00",
        "Inventarios": "320000.00",
    }
    assert balance["total_activos"] == balance["total_activo_corriente"] == "2620000.00"
    assert (balance["total_pasivos"], balance["total_patrimonio"]) == ("0.00", "2620000.00")
    # El patrimonio se abre en el resultado del ejercicio y lo demás
    assert sum(Decimal(p["valor"]) for p in balance["patrimonio"]) == 2620000
    assert balance["razon_corriente"] is None


def test_flujo_de_caja_real_y_proyectado(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    cabecera = encabezados(*DUENA)
    cliente.patch("/api/proyecciones/supuestos", json={"caja_contada": "1000000"}, headers=cabecera)
    persona = negocio.tienda.cliente()
    venta = negocio.vender(persona, [Linea(negocio.cobija, 300000, 100000)], credito=True)
    negocio.tienda.sesion.add(
        CuentaPorCobrar(
            venta_id=venta.id,
            cliente_id=persona.id,
            valor_inicial=Decimal(300000),
            saldo=Decimal(300000),
            fecha_vencimiento=datetime.now(BOGOTA).date(),
        )
    )
    negocio.tienda.sesion.flush()

    flujo = _get(cliente, cabecera, "flujo-de-caja?meses=3")

    meses = flujo["meses"]
    assert [m["proyectado"] for m in meses] == [False, False, False, True, True]
    assert (
        meses[2]["efectivo_al_cierre"] == "1000000.00"
    )  # el mes en curso cierra con la caja de hoy
    for m in meses:
        assert Decimal(m["efectivo_al_inicio"]) + Decimal(m["flujo_neto"]) == Decimal(
            m["efectivo_al_cierre"]
        )
    # Lo fiado hoy se espera según lo que tarda en pagar (30 días sin historial)
    assert Decimal(flujo["cartera_esperada"]) + Decimal(flujo["cartera_lenta"]) == 300000
    assert Decimal(flujo["cartera_esperada"]) == 300000


def test_proyeccion_sin_historia(cliente: TestClient, encabezados: Encabezados) -> None:
    proyeccion = _get(cliente, encabezados(*DUENA), "proyeccion")

    assert len(proyeccion["meses"]) == 12
    assert [e["escenario"] for e in proyeccion["escenarios"]] == [
        "CONSERVADOR",
        "BASE",
        "OPTIMISTA",
    ]
    assert proyeccion["suficiente"] is False
    assert proyeccion["mes_pico"] in {m["mes"] for m in proyeccion["meses"]}


def _historia_creciente(negocio: Negocio, meses: int, crecimiento: float) -> None:
    """Un cliente nuevo cada mes y ventas que crecen a ritmo fijo, sin temporada."""
    inicio = datetime.now(BOGOTA).date().replace(day=1)
    for k in range(meses, 0, -1):
        mes = sumar_meses(inicio, -k)
        indice = float(INDICES_TEXTILES[mes.month - 1])
        valor = round(1_000_000 * (1 + crecimiento) ** (meses - k) * indice, -3)
        negocio.vender(
            negocio.tienda.cliente(),
            [Linea(negocio.cobija, int(valor), int(valor) // 2)],
            _hace_dias(mes.replace(day=10)),
        )


def test_escenarios_salen_del_error_del_modelo(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    _historia_creciente(negocio, 6, 0.02)

    proyeccion = _get(cliente, encabezados(*DUENA), "proyeccion")

    # La venta crece un 2 % al mes quitada la temporada: la recta lo encuentra
    assert abs(Decimal(proyeccion["tendencia_mensual_pct"]) - 2) <= Decimal("0.1")
    for m in proyeccion["meses"]:
        assert (
            Decimal(m["ventas_conservador"])
            <= Decimal(m["ventas"])
            <= Decimal(m["ventas_optimista"])
        )
    # El rango se abre a medida que el mes se aleja
    primero, ultimo = proyeccion["meses"][0], proyeccion["meses"][-1]
    assert Decimal(ultimo["ventas_optimista"]) / Decimal(ultimo["ventas"]) >= Decimal(
        primero["ventas_optimista"]
    ) / Decimal(primero["ventas"])


def test_ajuste_de_impulsor_con_justificacion_y_auditoria(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    cabecera = encabezados(*DUENA)
    _historia_creciente(negocio, 4, 0)
    ruta = "/api/proyecciones/impulsores/TICKET"

    corta = cliente.put(
        ruta, json={"valor": "3000000", "justificacion": "porque sí"}, headers=cabecera
    )
    assert corta.status_code == 422

    ajustada = cliente.put(
        ruta,
        json={"valor": "3000000", "justificacion": "Nueva línea de duvets premium"},
        headers=cabecera,
    )
    assert ajustada.status_code == 200, ajustada.text
    ticket = next(i for i in ajustada.json()["impulsores"] if i["clave"] == "TICKET")
    assert ticket["vigente"] == "3000000"
    assert ticket["fuera_de_rango"] is True  # el máximo observado es mucho menor
    assert ticket["ajuste"]["justificacion"] == "Nueva línea de duvets premium"

    cliente.put(
        ruta,
        json={"valor": "1500000", "justificacion": "Precio medio de la nueva línea"},
        headers=cabecera,
    )
    restablecida = cliente.delete(ruta, headers=cabecera).json()
    ticket = next(i for i in restablecida["impulsores"] if i["clave"] == "TICKET")
    assert ticket["vigente"] == ticket["calculado"]
    assert ticket["ajuste"] is None

    historial = _get(cliente, cabecera, "impulsores/historial")
    # Nada se borra: los dos ajustes quedan, retirados
    assert len(historial) == 2
    assert all(h["retirado_en"] for h in historial)


def test_ajuste_fuera_de_los_limites(cliente: TestClient, encabezados: Encabezados) -> None:
    respuesta = cliente.put(
        "/api/proyecciones/impulsores/MARGEN",
        json={"valor": "120", "justificacion": "Un margen imposible de alcanzar"},
        headers=encabezados(*DUENA),
    )

    assert respuesta.status_code == 422


def test_precision_con_prueba_historica_y_registro(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    _historia_creciente(negocio, 6, 0.02)
    cabecera = encabezados(*DUENA)

    precision = _get(cliente, cabecera, "precision")

    # El primer mes arrancó a medias y no cuenta; de los cinco restantes, cada uno desde
    # el cuarto se proyecta solo con los anteriores
    assert len(precision["prueba_historica"]) == 2
    assert Decimal(precision["precision_historica_pct"]) >= 95
    # El mes en curso queda registrado y todavía no tiene real
    actual = datetime.now(BOGOTA).strftime("%Y-%m")
    assert precision["registradas"][0]["mes"] == actual
    assert precision["registradas"][0]["real"] is None
    # Consultar otra vez no lo registra de nuevo
    assert len(_get(cliente, cabecera, "precision")["registradas"]) == 1


def test_regresion_exacta() -> None:
    inicio = date(2026, 1, 1)
    puntos = [(sumar_meses(inicio, k), 1000 * 1.03**k) for k in range(5)]

    recta = estadistica.regresion(puntos)

    assert recta is not None
    assert abs(math.exp(recta.pendiente) - 1.03) < 1e-9
    assert recta.error_estandar < 1e-9
    assert estadistica.regresion(puntos[:2]) is None


def test_sin_permiso_de_costos(cliente: TestClient, encabezados: Encabezados) -> None:
    respuesta = cliente.get("/api/proyecciones/balance", headers=encabezados("proyecciones.ver"))

    assert respuesta.status_code == 403
