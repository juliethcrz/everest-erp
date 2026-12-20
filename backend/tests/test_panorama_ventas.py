"""Lista de ventas con pestañas y búsqueda, y el panorama de la pantalla 2."""

from decimal import Decimal

from fastapi.testclient import TestClient

from everest_api.modulos.terceros.modelos import Tercero
from tests.conftest import Encabezados
from tests.test_credito_y_devoluciones import ADMIN, CAJERA, _a_credito, _abonar
from tests.test_credito_y_devoluciones import marta as marta  # noqa: F401  (fixture)
from tests.test_ventas import Local, _vender, _venta
from tests.test_ventas import local as local  # noqa: F401  (fixture)


def _tres_ventas(
    cliente: TestClient, cabecera: dict[str, str], local: Local, marta: Tercero
) -> None:
    # De contado: cobrada. A crédito sin abonos: crédito. A crédito con un abono: pendiente
    _vender(cliente, cabecera, _venta(local, (local.sabana, 2, 0)))
    _vender(cliente, cabecera, _a_credito(local, marta, 1))
    _vender(cliente, cabecera, _a_credito(local, marta, 1))
    # El abono va a la deuda más antigua: la primera venta a crédito queda a medio pagar
    _abonar(cliente, cabecera, marta, "50000")


def _lista(cliente: TestClient, cabecera: dict[str, str], consulta: str = "") -> list[dict]:  # type: ignore[type-arg]
    respuesta = cliente.get(f"/api/ventas{consulta}", headers=cabecera)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()["elementos"]  # type: ignore[no-any-return]


def test_cada_venta_dice_como_va_su_cobro(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero
) -> None:
    cabecera = encabezados(*ADMIN)
    _tres_ventas(cliente, cabecera, local, marta)

    ventas = _lista(cliente, cabecera)
    situaciones = sorted(v["situacion"] for v in ventas)
    assert situaciones == ["COBRADA", "CREDITO", "PENDIENTE"]

    contado = next(v for v in ventas if v["situacion"] == "COBRADA")
    assert contado["unidades"] == 2
    assert contado["lineas"] == 1
    assert contado["producto"] == "Sábana"
    assert Decimal(contado["saldo"]) == 0
    assert contado["vence"] is None
    assert contado["ganancia"] is not None

    pendiente = next(v for v in ventas if v["situacion"] == "PENDIENTE")
    assert Decimal(pendiente["saldo"]) == Decimal(pendiente["total"]) - 50000
    assert pendiente["vence"] is not None


def test_las_pestanas_filtran_la_lista(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero
) -> None:
    cabecera = encabezados(*ADMIN)
    _tres_ventas(cliente, cabecera, local, marta)

    for pestana in ("COBRADA", "CREDITO", "PENDIENTE"):
        ventas = _lista(cliente, cabecera, f"?situacion={pestana}")
        assert [v["situacion"] for v in ventas] == [pestana]
    assert _lista(cliente, cabecera, "?situacion=ANULADA") == []


def test_busca_por_producto_cliente_o_numero_sin_tildes(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero
) -> None:
    cabecera = encabezados(*ADMIN)
    _tres_ventas(cliente, cabecera, local, marta)

    assert len(_lista(cliente, cabecera, "?buscar=sabana")) == 1
    assert len(_lista(cliente, cabecera, "?buscar=MARTA")) == 2
    numero = _lista(cliente, cabecera)[0]["numero"]
    assert [v["numero"] for v in _lista(cliente, cabecera, f"?buscar={numero}")] == [numero]
    assert _lista(cliente, cabecera, "?buscar=cortina") == []


def test_el_vendedor_no_ve_ganancias_ni_margen(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero
) -> None:
    _tres_ventas(cliente, encabezados(*ADMIN), local, marta)
    cabecera = encabezados(*CAJERA)

    assert all(v["ganancia"] is None and v["margen_pct"] is None for v in _lista(cliente, cabecera))
    panorama = cliente.get("/api/ventas/panorama", headers=cabecera).json()
    assert panorama["margen"] is None


def test_el_panorama_cuenta_cada_pestana_y_reparte_los_medios(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero
) -> None:
    cabecera = encabezados(*ADMIN)
    _tres_ventas(cliente, cabecera, local, marta)

    respuesta = cliente.get("/api/ventas/panorama", headers=cabecera)
    assert respuesta.status_code == 200, respuesta.text
    panorama = respuesta.json()

    assert panorama["conteos"] == {"COBRADA": 1, "PENDIENTE": 1, "CREDITO": 1, "ANULADA": 0}
    assert panorama["mes"]["numero_ventas"] == 3
    totales = {k: Decimal(v) for k, v in panorama["totales"].items()}
    assert totales["total"] == totales["cobrado"] + totales["pendiente"]
    assert totales["pendiente"] == 2 * 200000 - 50000
    assert {m["medio"] for m in panorama["medios"]} == {"NEQUI", "CREDITO"}
    assert sum(Decimal(m["participacion_pct"]) for m in panorama["medios"]) == 100
    assert panorama["mejores_clientes"][0]["nombre"] == "Marta Gómez"
    assert panorama["margen"] is not None
    assert any(a["tipo"] == "clientes_nuevos" for a in panorama["avisos"])
