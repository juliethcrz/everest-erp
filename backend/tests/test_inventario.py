from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from everest_api.modulos.catalogo.modelos import Categoria, Producto, Variante
from everest_api.modulos.inventario.modelos import Lote, Movimiento, TipoMovimiento
from everest_api.modulos.nucleo.modelos import Sede
from tests.conftest import Encabezados

HACE_UNA_SEMANA = datetime.now(UTC) - timedelta(days=7)


@dataclass
class Bodega:
    sede: Sede
    con_stock: Variante
    agotada: Variante


@pytest.fixture
def bodega(sesion: Session) -> Bodega:
    sede = Sede(nombre="Chiscas", ciudad="Chiscas")
    producto = Producto(
        codigo="EDR-001",
        nombre="Edredón doble faz",
        categoria=Categoria(nombre="Edredones", prefijo="EDR"),
    )
    con_stock = Variante(
        producto=producto, sku="EDR-001-01", precio_venta=Decimal(150000), stock_minimo=5
    )
    agotada = Variante(
        producto=producto, sku="EDR-001-02", precio_venta=Decimal(150000), stock_minimo=2
    )
    sesion.add_all([sede, producto, con_stock, agotada])
    sesion.flush()

    for dias, costo in [(0, 20000), (3, 30000)]:
        sesion.add(
            Lote(
                variante_id=con_stock.id,
                sede_id=sede.id,
                fecha_entrada=HACE_UNA_SEMANA + timedelta(days=dias),
                costo_unitario=Decimal(costo),
                cantidad_inicial=10,
                cantidad_disponible=10,
                origen_tipo="PRUEBA",
            )
        )
    sesion.flush()
    return Bodega(sede, con_stock, agotada)


def _existencias(
    cliente: TestClient, cabecera: dict[str, str], bodega: Bodega, extra: str = ""
) -> Any:
    url = f"/api/inventario/existencias?sede_id={bodega.sede.id}{extra}"
    return cliente.get(url, headers=cabecera).json()


def test_existencias_suman_los_lotes_e_incluyen_las_agotadas(
    cliente: TestClient, encabezados: Encabezados, bodega: Bodega
) -> None:
    filas = _existencias(cliente, encabezados("inventario.ver"), bodega)["elementos"]

    por_sku = {f["sku"]: f for f in filas}
    assert por_sku["EDR-001-01"]["cantidad"] == 20
    assert por_sku["EDR-001-02"]["cantidad"] == 0
    assert por_sku["EDR-001-02"]["bajo_minimo"] is True


def test_el_costo_solo_lo_ve_quien_tiene_permiso(
    cliente: TestClient, encabezados: Encabezados, bodega: Bodega
) -> None:
    vendedor = _existencias(cliente, encabezados("inventario.ver"), bodega, "&buscar=EDR-001-01")
    dueno = _existencias(
        cliente, encabezados("inventario.ver", "costos.ver"), bodega, "&buscar=EDR-001-01"
    )

    assert vendedor["elementos"][0]["costo_promedio"] is None
    # Promedio ponderado: 10 a 20.000 y 10 a 30.000
    assert dueno["elementos"][0]["costo_promedio"] == "25000.00"


def test_filtrar_solo_lo_que_esta_bajo_el_minimo(
    cliente: TestClient, encabezados: Encabezados, bodega: Bodega
) -> None:
    resultado = _existencias(
        cliente, encabezados("inventario.ver"), bodega, "&solo_bajo_minimo=true"
    )

    assert [f["sku"] for f in resultado["elementos"]] == ["EDR-001-02"]


def test_kardex_lleva_el_saldo_acumulado(
    cliente: TestClient, encabezados: Encabezados, bodega: Bodega, sesion: Session
) -> None:
    for dias, tipo, cantidad in [
        (0, TipoMovimiento.ENTRADA_COMPRA, 10),
        (1, TipoMovimiento.ENTRADA_COMPRA, 5),
        (2, TipoMovimiento.SALIDA_VENTA, 3),
    ]:
        sesion.add(
            Movimiento(
                variante_id=bodega.con_stock.id,
                sede_id=bodega.sede.id,
                tipo=tipo,
                fecha=HACE_UNA_SEMANA + timedelta(days=dias),
                cantidad=cantidad,
                costo_total=Decimal(cantidad * 20000),
            )
        )
    sesion.flush()

    kardex = cliente.get(
        f"/api/inventario/kardex/{bodega.con_stock.id}?sede_id={bodega.sede.id}",
        headers=encabezados("inventario.ver"),
    ).json()

    assert [m["saldo"] for m in kardex["movimientos"]] == [10, 15, 12]
    assert [m["salida"] for m in kardex["movimientos"]] == [0, 0, 3]
    assert kardex["saldo_actual"] == 12
    assert kardex["movimientos"][0]["costo_total"] is None


def test_sede_inexistente_responde_404(cliente: TestClient, encabezados: Encabezados) -> None:
    respuesta = cliente.get(
        "/api/inventario/existencias?sede_id=00000000-0000-0000-0000-000000000000",
        headers=encabezados("inventario.ver"),
    )

    assert respuesta.status_code == 404
