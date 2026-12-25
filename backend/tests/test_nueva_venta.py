"""La pantalla de nueva venta: buscador, cotización y crédito con abono inicial."""

from decimal import Decimal
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from everest_api.modulos.cartera.modelos import CuentaPorCobrar
from everest_api.modulos.catalogo.modelos import Producto, Variante
from everest_api.modulos.terceros.modelos import Tercero
from tests.conftest import Encabezados
from tests.test_credito_y_devoluciones import ADMIN, CAJERA, _a_credito
from tests.test_credito_y_devoluciones import marta as marta  # noqa: F401  (fixture)
from tests.test_ventas import DUENA, VENDEDOR, Local, _vender, _venta
from tests.test_ventas import local as local  # noqa: F401  (fixture)


def _cotizar(cliente: TestClient, cabecera: dict[str, str], local: Local, *items: Any) -> Any:
    respuesta = cliente.post(
        "/api/ventas/cotizacion",
        json={
            "sede_id": str(local.sede.id),
            "items": [
                {"variante_id": str(v.id), "cantidad": n, "descuento_pct": str(d)}
                for v, n, d in items
            ],
        },
        headers=cabecera,
    )
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def test_el_buscador_trae_precio_y_stock_de_la_sede(
    cliente: TestClient, encabezados: Encabezados, local: Local, sesion: Session
) -> None:
    sin_stock = Variante(
        producto=Producto(
            codigo="EDR-002", nombre="Edredón king", categoria=local.edredon.producto.categoria
        ),
        sku="EDR-002-01",
        precio_venta=Decimal(260000),
    )
    sesion.add(sin_stock)
    sesion.flush()

    productos = cliente.get(
        f"/api/ventas/productos?sede_id={local.sede.id}&buscar=edredon",
        headers=encabezados(*VENDEDOR),
    ).json()

    assert [p["sku"] for p in productos] == ["EDR-001-01", "EDR-002-01"]
    assert productos[0]["disponible"] == 7
    assert productos[0]["detalle"] == "Doble"
    assert Decimal(productos[0]["precio"]) == 200000
    assert productos[1]["disponible"] == 0


def test_la_cotizacion_da_los_mismos_totales_que_la_venta(
    cliente: TestClient, encabezados: Encabezados, local: Local
) -> None:
    cabecera = encabezados(*DUENA)
    items = ((local.edredon, 3, 10), (local.sabana, 1, 0))

    cotizacion = _cotizar(cliente, cabecera, local, *items)
    venta = _vender(cliente, cabecera, _venta(local, *items)).json()

    assert cotizacion["valida"] is True
    assert cotizacion["unidades"] == 4
    for campo in ("subtotal", "descuento", "iva", "total"):
        assert Decimal(cotizacion[campo]) == Decimal(venta[campo]), campo
    # PEPS: dos edredones a 100.000 y uno a 120.000, más una sábana a 40.000
    assert Decimal(cotizacion["costo"]) == Decimal(venta["costo_total"]) == 360000
    assert Decimal(cotizacion["ganancia"]) == Decimal(venta["ganancia"])


def test_la_cotizacion_no_muestra_costos_al_vendedor(
    cliente: TestClient, encabezados: Encabezados, local: Local
) -> None:
    cotizacion = _cotizar(cliente, encabezados(*VENDEDOR), local, (local.edredon, 1, 0))

    assert cotizacion["costo"] is None
    assert cotizacion["ganancia"] is None
    assert cotizacion["lineas"][0]["costo"] is None


def test_la_cotizacion_senala_lo_que_impide_vender(
    cliente: TestClient, encabezados: Encabezados, local: Local
) -> None:
    cotizacion = _cotizar(
        cliente, encabezados(*VENDEDOR), local, (local.edredon, 9, 0), (local.sabana, 1, 40)
    )

    edredon, sabana = cotizacion["lineas"]
    assert cotizacion["valida"] is False
    assert edredon["problema"] == "Solo hay 7"
    assert edredon["disponible"] == 7
    assert "máximo permitido" in sabana["problema"]


def test_credito_con_abono_inicial(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero, sesion: Session
) -> None:
    datos = _a_credito(local, marta) | {"pagos": [{"medio_pago": "NEQUI", "valor": "150000"}]}

    venta = _vender(cliente, encabezados(*CAJERA), datos).json()

    cuenta = sesion.scalars(select(CuentaPorCobrar)).one()
    assert venta["forma_pago"] == "CREDITO"
    assert [p["medio_pago"] for p in venta["pagos"]] == ["NEQUI"]
    # Solo lo que no pagó hoy queda en Cartera
    assert cuenta.valor_inicial == cuenta.saldo == Decimal(250000)


def test_el_cupo_se_mide_con_lo_que_queda_fiado(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero
) -> None:
    # Tres edredones son 600.000; su cupo es 500.000, pero paga 200.000 hoy
    datos = _a_credito(local, marta, unidades=3) | {
        "pagos": [{"medio_pago": "EFECTIVO", "valor": "200000"}]
    }

    assert _vender(cliente, encabezados(*CAJERA), datos).status_code == 201


def test_si_paga_todo_hoy_no_es_credito(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero
) -> None:
    datos = _a_credito(local, marta) | {"pagos": [{"medio_pago": "NEQUI", "valor": "400000"}]}

    respuesta = _vender(cliente, encabezados(*ADMIN), datos)

    assert respuesta.status_code == 422
    assert "regístrela de contado" in respuesta.json()["detail"]


def test_el_credito_no_lleva_un_solo_medio_de_pago(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero
) -> None:
    datos = _a_credito(local, marta) | {"medio_pago": "NEQUI"}

    assert _vender(cliente, encabezados(*CAJERA), datos).status_code == 422
