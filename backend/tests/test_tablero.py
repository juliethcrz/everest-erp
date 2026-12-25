from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from fastapi.testclient import TestClient

from everest_api.modulos.cartera.modelos import CuentaPorCobrar
from everest_api.modulos.finanzas.resultado import BOGOTA
from everest_api.modulos.tablero.esquemas import TipoPeriodo
from everest_api.modulos.tablero.servicio import periodo_de
from tests.conftest import Encabezados
from tests.test_clientes import Tienda
from tests.test_clientes import tienda as tienda  # noqa: F401  (fixture)

DUENA = ("dashboard.ver", "costos.ver")


def _get(cliente: TestClient, cabecera: dict[str, str], ruta: str) -> Any:
    respuesta = cliente.get(f"/api/tablero/{ruta}", headers=cabecera)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def test_resumen_del_mes(cliente: TestClient, encabezados: Encabezados, tienda: Tienda) -> None:
    marta = tienda.cliente(municipio_codigo="15180")
    tienda.vender(marta, 0, 600000, 336000)
    tienda.vender(marta, 0, 400000, 224000, credito=True)

    resumen = _get(cliente, encabezados(*DUENA), "resumen?periodo=MES")

    assert resumen["ventas"]["total"] == "1000000.00"
    assert resumen["ventas"]["numero_ventas"] == 2
    # Entró solo lo de contado: lo fiado todavía no es caja
    assert resumen["caja"]["entro"] == "600000.00"
    assert resumen["margen"]["margen_pct"] == "44.0"
    assert resumen["meta"]["meta"] == "7000000.00"
    assert resumen["meta"]["avance_pct"] == "14.3"
    assert resumen["meta"]["ventas_que_faltan"] == 12


def test_sin_permiso_de_costos_no_hay_margen(
    cliente: TestClient, encabezados: Encabezados, tienda: Tienda
) -> None:
    tienda.vender(tienda.cliente(), 0, 600000, 336000)

    resumen = _get(cliente, encabezados("dashboard.ver"), "resumen")

    assert resumen["margen"] is None
    assert resumen["para_no_perder"] is None


def test_mapa_de_ventas_por_territorio(
    cliente: TestClient, encabezados: Encabezados, tienda: Tienda
) -> None:
    chiscas = tienda.cliente("Marta Gómez", municipio_codigo="15180")
    bogota = tienda.cliente("Andrea Suárez", municipio_codigo="11001")
    tienda.cliente("Luis Carreño")  # sin municipio
    tienda.vender(chiscas, 40, 300000, 150000)
    tienda.vender(chiscas, 5, 200000, 100000)
    tienda.vender(bogota, 2, 150000, 80000)

    mapa = _get(cliente, encabezados(*DUENA), "territorio")

    assert (mapa["departamentos_con_ventas"], mapa["total_departamentos"]) == (2, 33)
    assert (mapa["municipios_con_ventas"], mapa["total_municipios"]) == (2, 1122)
    assert mapa["clientes_sin_municipio"] == 1
    primero = mapa["por_municipio"][0]
    assert (primero["nombre"], primero["departamento"]) == ("Chiscas", "Boyacá")
    assert (primero["ventas"], primero["clientes"]) == ("500000.00", 1)
    assert (primero["latitud"], primero["longitud"]) == ("6.68649", "-72.40178")
    assert [d["nombre"] for d in mapa["por_departamento"]] == ["Boyacá", "Bogotá, D.C."]


def test_productos_que_mas_mueven(
    cliente: TestClient, encabezados: Encabezados, tienda: Tienda
) -> None:
    marta = tienda.cliente()
    tienda.vender(marta, 0, 200000, 100000, variante=tienda.edredon)
    tienda.vender(marta, 0, 80000, 40000, variante=tienda.sabana)

    productos = _get(cliente, encabezados(*DUENA), "productos")

    assert [p["sku"] for p in productos] == ["EDR-001-01", "EDR-001-02"]
    assert productos[0]["participacion_pct"] == "71.4"
    assert productos[0]["estado_stock"] == "AGOTADO"


def test_alertas_inteligentes(
    cliente: TestClient, encabezados: Encabezados, tienda: Tienda
) -> None:
    fiel = tienda.cliente("Miriam Cuadros", municipio_codigo="15180")
    for dias in (90, 80, 70, 61):  # compraba cada 10 días y lleva 61 sin volver
        tienda.vender(fiel, dias, 100000, 50000)
    morosa = tienda.cliente("Rosa Pinzón")
    venta = tienda.vender(morosa, 50, 300000, 150000, credito=True)
    tienda.sesion.add(
        CuentaPorCobrar(
            venta_id=venta.id,
            cliente_id=morosa.id,
            valor_inicial=Decimal(300000),
            saldo=Decimal(300000),
            fecha_vencimiento=datetime.now(BOGOTA).date() - timedelta(days=20),
        )
    )
    tienda.sesion.flush()

    alertas = {a["tipo"]: a for a in _get(cliente, encabezados(*DUENA), "alertas")}

    assert alertas["CARTERA_VENCIDA"]["severidad"] == "CRITICA"
    assert "$300.000 en 1 cuentas" in alertas["CARTERA_VENCIDA"]["detalle"]
    assert alertas["CLIENTE_DORMIDO"]["detalle"].startswith("Miriam Cuadros: 61 días")
    assert "cada 10" in alertas["CLIENTE_DORMIDO"]["detalle"]
    assert "1 cliente sin municipio queda fuera del mapa" in alertas["DATOS_INCOMPLETOS"]["detalle"]
    assert list(alertas)[0] == "CARTERA_VENCIDA"


def test_historial_y_actividad(
    cliente: TestClient, encabezados: Encabezados, tienda: Tienda
) -> None:
    marta = tienda.cliente()
    tienda.vender(marta, 0, 250000, 120000)
    cabecera = encabezados(*DUENA)

    historial = _get(cliente, cabecera, "historial?meses=6")
    actividad = _get(cliente, cabecera, "actividad")

    assert len(historial) == 6
    assert historial[-1]["ventas"] == "250000.00"
    assert actividad[0]["descripcion"] == "Venta a Marta Gómez"


def test_el_tablero_exige_permiso(cliente: TestClient, encabezados: Encabezados) -> None:
    respuesta = cliente.get("/api/tablero/resumen", headers=encabezados("ventas.crear"))

    assert respuesta.status_code == 403


def test_periodos_del_tablero() -> None:
    jueves = date(2026, 12, 10)

    assert periodo_de(TipoPeriodo.SEMANA, jueves).desde == date(2026, 12, 7)
    assert periodo_de(TipoPeriodo.MES, jueves).desde == date(2026, 12, 1)
    assert periodo_de(TipoPeriodo.ANIO, jueves).desde == date(2026, 1, 1)
