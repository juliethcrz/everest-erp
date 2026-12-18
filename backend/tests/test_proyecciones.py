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
    assert (mes["ventas_brutas"], mes["descuentos"], mes["ventas_netas"]) == (
        "200000.00",
        "20000",
        "180000.00",
    )
    assert (mes["costo_de_ventas"], mes["utilidad_bruta"]) == ("110000.00", "70000.00")
    assert (mes["gastos"], mes["utilidad_operacional"]) == ("50000.00", "20000.00")
    assert mes["gastos_por_categoria"] == [{"categoria": "Arriendo", "valor": "50000.00"}]
    # Solo la segunda venta abrió cuenta: 100.000 menos el abono de 40.000
    assert mes["por_cobrar_al_cierre"] == "60000.00"
    assert estados["acumulado_del_anio"]["ventas_netas"] == "180000.00"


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
    assert punto["para_no_perder"] == "2000000"
    minimos = [Decimal(m["minimo"]) for m in punto["proximos_12"]]
    # Enero pide menos y diciembre más, pero el año suma lo mismo que 12 meses normales
    assert abs(sum(minimos, Decimal(0)) - 24_000_000) <= 12
    diciembre = next(m for m in punto["proximos_12"] if m["mes"].endswith("-12"))
    enero = next(m for m in punto["proximos_12"] if m["mes"].endswith("-01"))
    assert Decimal(diciembre["minimo"]) > Decimal(enero["minimo"]) * 2
    assert Decimal(diciembre["con_colchon"]) == (
        Decimal(diciembre["meta"]) * Decimal("1.1")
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

    activos = {a["nombre"]: a["valor"] for a in balance["activos"]}
    assert activos == {
        "Caja y bancos": "2000000.00",
        "Inventario al costo": "320000.00",
        "Cartera: lo que te deben": "300000.00",
    }
    assert (balance["total_pasivos"], balance["patrimonio"]) == ("0.00", "2620000.00")
    assert balance["activos_por_cada_peso_de_deuda"] is None
    assert balance["no_disponible_pct"] == "23.7"


def test_flujo_de_caja_real_y_proyectado(
    cliente: TestClient, encabezados: Encabezados, negocio: Negocio
) -> None:
    cabecera = encabezados(*DUENA)
    cliente.patch("/api/proyecciones/supuestos", json={"caja_contada": "1000000"}, headers=cabecera)
    clienta = negocio.tienda.cliente()
    venta = negocio.vender(clienta, [Linea(negocio.cobija, 300000, 100000)], credito=True)
    negocio.tienda.sesion.add(
        CuentaPorCobrar(
            venta_id=venta.id,
            cliente_id=clienta.id,
            valor_inicial=Decimal(300000),
            saldo=Decimal(300000),
            fecha_vencimiento=datetime.now(BOGOTA).date(),
        )
    )
    negocio.tienda.sesion.flush()

    flujo = _get(cliente, cabecera, "flujo-de-caja?meses=3")

    meses = flujo["meses"]
    assert [m["proyectado"] for m in meses] == [False, False, False, True, True]
    assert meses[2]["caja_al_cerrar"] == "1000000.00"  # el mes en curso cierra con la caja de hoy
    # Lo fiado hoy se espera según lo que tarda en pagar (30 días sin historial)
    assert Decimal(flujo["cartera_esperada"]) + Decimal(flujo["cartera_lenta"]) == 300000
    assert Decimal(flujo["cartera_esperada"]) == 300000


def test_escenario_con_su_pico(cliente: TestClient, encabezados: Encabezados) -> None:
    proyeccion = _get(cliente, encabezados(*DUENA), "escenarios/OPTIMISTA")

    assert proyeccion["crecimiento_mensual_pct"] == "3.00"
    assert len(proyeccion["meses"]) == 12
    assert proyeccion["mes_pico"] in {m["mes"] for m in proyeccion["meses"]}


def test_sin_permiso_de_costos(cliente: TestClient, encabezados: Encabezados) -> None:
    respuesta = cliente.get("/api/proyecciones/balance", headers=encabezados("proyecciones.ver"))

    assert respuesta.status_code == 403
