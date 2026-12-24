"""La pantalla de inventario: estado de cada variante, panorama y ficha con lotes."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from everest_api.modulos.catalogo.modelos import Variante
from everest_api.modulos.inventario.modelos import Lote, Movimiento, TipoMovimiento
from tests.conftest import Encabezados
from tests.test_inventario import Bodega
from tests.test_inventario import bodega as bodega  # noqa: F401  (fixture)

VE = ("inventario.ver",)
DUENA = ("inventario.ver", "costos.ver")


@pytest.fixture
def bajo(sesion: Session, bodega: Bodega) -> Variante:
    """Dos unidades con mínimo de cinco, y tres vendidas hace diez días."""
    variante = Variante(
        producto=bodega.con_stock.producto,
        sku="EDR-001-03",
        precio_venta=Decimal(100000),
        stock_minimo=5,
    )
    sesion.add(variante)
    sesion.flush()
    hace_10 = datetime.now(UTC) - timedelta(days=10)
    sesion.add_all(
        [
            Lote(
                variante_id=variante.id,
                sede_id=bodega.sede.id,
                fecha_entrada=hace_10 - timedelta(days=5),
                costo_unitario=Decimal(40000),
                cantidad_inicial=5,
                cantidad_disponible=2,
                origen_tipo="COMPRA",
            ),
            Movimiento(
                variante_id=variante.id,
                sede_id=bodega.sede.id,
                tipo=TipoMovimiento.SALIDA_VENTA,
                fecha=hace_10,
                cantidad=3,
                costo_total=Decimal(120000),
            ),
        ]
    )
    sesion.flush()
    return variante


def _get(cliente: TestClient, cabecera: dict[str, str], url: str) -> Any:
    respuesta = cliente.get(url, headers=cabecera)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def test_cada_variante_trae_su_estado_y_las_pestanas_sus_conteos(
    cliente: TestClient, encabezados: Encabezados, bodega: Bodega, bajo: Variante
) -> None:
    pagina = _get(cliente, encabezados(*VE), f"/api/inventario/productos?sede_id={bodega.sede.id}")

    estados = {p["sku"]: (p["estado"], p["sin_ventas"]) for p in pagina["elementos"]}
    assert estados == {
        "EDR-001-01": ("DISPONIBLE", True),
        "EDR-001-02": ("AGOTADO", False),
        "EDR-001-03": ("BAJO", False),
    }
    assert pagina["todos"] == 3
    assert pagina["conteos"] == {"DISPONIBLE": 1, "BAJO": 1, "AGOTADO": 1, "SIN_VENTAS": 1}
    assert {p["sku"]: p["vendidas_30_dias"] for p in pagina["elementos"]}["EDR-001-03"] == 3


def test_filtrar_por_pestana_y_sin_costos_para_el_vendedor(
    cliente: TestClient, encabezados: Encabezados, bodega: Bodega, bajo: Variante
) -> None:
    url = f"/api/inventario/productos?sede_id={bodega.sede.id}&filtro=BAJO"
    pagina = _get(cliente, encabezados(*VE), url)

    assert [p["sku"] for p in pagina["elementos"]] == ["EDR-001-03"]
    assert pagina["total"] == 1
    assert pagina["elementos"][0]["valor"] is None
    assert pagina["elementos"][0]["costo_promedio"] is None


def test_panorama_del_inventario(
    cliente: TestClient, encabezados: Encabezados, bodega: Bodega, bajo: Variante
) -> None:
    panorama = _get(
        cliente, encabezados(*DUENA), f"/api/inventario/panorama?sede_id={bodega.sede.id}"
    )

    assert panorama["referencias"] == 3
    assert panorama["unidades"] == 22
    # 10 a 20.000 + 10 a 30.000 + 2 a 40.000
    assert Decimal(panorama["valor_costo"]) == 580000
    assert Decimal(panorama["valor_venta"]) == 20 * 150000 + 2 * 100000
    assert Decimal(panorama["valor_sin_ventas"]) == 500000
    assert panorama["unidades_sin_ventas"] == 20
    assert panorama["salidas_30_dias"] == 3
    # Primero lo que se vende aunque esté bajo; después lo agotado
    assert [p["sku"] for p in panorama["por_reponer"]] == ["EDR-001-03", "EDR-001-02"]
    assert panorama["por_categoria"][0]["categoria"] == "Edredones"
    assert Decimal(panorama["por_categoria"][0]["participacion_pct"]) == 100


def test_el_vendedor_ve_el_panorama_sin_costos(
    cliente: TestClient, encabezados: Encabezados, bodega: Bodega
) -> None:
    panorama = _get(cliente, encabezados(*VE), f"/api/inventario/panorama?sede_id={bodega.sede.id}")

    assert panorama["valor_costo"] is None
    assert panorama["margen_potencial_pct"] is None
    # La participación por categoría va a precio de venta
    assert Decimal(panorama["por_categoria"][0]["valor"]) == 20 * 150000


def test_la_ficha_trae_los_lotes_en_orden_peps(
    cliente: TestClient, encabezados: Encabezados, bodega: Bodega
) -> None:
    url = f"/api/inventario/productos/{bodega.con_stock.id}?sede_id={bodega.sede.id}"

    duena = _get(cliente, encabezados(*DUENA), url)
    vendedor = _get(cliente, encabezados(*VE), url)

    assert [Decimal(lote["costo_unitario"]) for lote in duena["lotes"]] == [20000, 30000]
    assert Decimal(duena["producto"]["costo_promedio"]) == 25000
    assert all(lote["costo_unitario"] is None for lote in vendedor["lotes"])
    assert duena["producto"]["cantidad"] == 20
