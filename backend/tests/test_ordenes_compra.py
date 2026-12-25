from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from everest_api.modulos.catalogo.modelos import Variante
from everest_api.modulos.compras.esquemas import EstadoSugerencia
from everest_api.modulos.compras.sugerencias import Datos, calcular
from everest_api.modulos.nucleo.modelos import Secuencia
from tests.conftest import Encabezados
from tests.test_compras import COMPRADOR, Escenario
from tests.test_compras import escenario as escenario  # noqa: F401  (fixture)


@pytest.fixture
def con_ordenes(escenario: Escenario, sesion: Session) -> Escenario:
    sesion.add(Secuencia(codigo="ORDEN_COMPRA", prefijo="OC"))
    sesion.flush()
    return escenario


def _orden(e: Escenario) -> dict[str, Any]:
    return {
        "proveedor_id": str(e.proveedor.id),
        "sede_id": str(e.sede.id),
        "llegada_esperada": "2026-12-20",
        "items": [
            {"variante_id": str(e.sabana.id), "cantidad": 10, "costo_acordado": "20000"},
            {"variante_id": str(e.edredon.id), "cantidad": 5, "costo_acordado": "40000"},
        ],
    }


def _crear(cliente: TestClient, cabecera: dict[str, str], e: Escenario) -> Any:
    return cliente.post("/api/compras/ordenes", json=_orden(e), headers=cabecera).json()


def _recibir(
    cliente: TestClient, cabecera: dict[str, str], orden: Any, *items: tuple[Variante, int, str]
) -> Any:
    return cliente.post(
        f"/api/compras/ordenes/{orden['id']}/recepciones",
        json={
            "factura_proveedor": "FC-8821",
            "transporte": "40000",
            "items": [
                {"variante_id": str(v.id), "cantidad": n, "costo_unitario": costo}
                for v, n, costo in items
            ],
        },
        headers=cabecera,
    )


def _saldo(cliente: TestClient, cabecera: dict[str, str], e: Escenario, v: Variante) -> int:
    kardex = cliente.get(
        f"/api/inventario/kardex/{v.id}?sede_id={e.sede.id}", headers=cabecera
    ).json()
    return kardex["saldo_actual"]  # type: ignore[no-any-return]


def test_la_orden_no_mueve_el_inventario(
    cliente: TestClient, encabezados: Encabezados, con_ordenes: Escenario
) -> None:
    cabecera = encabezados(*COMPRADOR)

    orden = _crear(cliente, cabecera, con_ordenes)

    assert orden["numero"] == "OC-000001"
    assert orden["estado"] == "POR_LLEGAR"
    assert (orden["unidades"], orden["valor"]) == (15, "400000.00")
    assert _saldo(cliente, cabecera, con_ordenes, con_ordenes.sabana) == 0


def test_llegada_parcial_deja_pendiente_lo_que_falta(
    cliente: TestClient, encabezados: Encabezados, con_ordenes: Escenario, sesion: Session
) -> None:
    cabecera = encabezados(*COMPRADOR)
    orden = _crear(cliente, cabecera, con_ordenes)
    # Llegó un producto que no se pidió, como pasa con los proveedores de San Victorino
    extra = Variante(
        producto=con_ordenes.sabana.producto, sku="SAB-001-02", precio_venta=Decimal(60000)
    )
    sesion.add(extra)
    sesion.flush()

    recepcion = _recibir(
        cliente,
        cabecera,
        orden,
        (con_ordenes.sabana, 10, "20000"),
        (con_ordenes.edredon, 3, "40000"),
        (extra, 2, "20000"),
    ).json()
    despues = cliente.get(f"/api/compras/ordenes/{orden['id']}", headers=cabecera).json()

    assert recepcion["orden_id"] == orden["id"]
    assert recepcion["factura_proveedor"] == "FC-8821"
    assert [i["es_adicional"] for i in recepcion["items"]] == [False, False, True]
    assert despues["estado"] == "RECIBIDA_A_MEDIAS"
    assert {i["sku"]: i["pendiente"] for i in despues["items"]} == {
        "SAB-001-01": 0,
        "EDR-001-01": 2,
    }
    assert _saldo(cliente, cabecera, con_ordenes, extra) == 2


def test_la_segunda_llegada_cierra_la_orden(
    cliente: TestClient, encabezados: Encabezados, con_ordenes: Escenario
) -> None:
    cabecera = encabezados(*COMPRADOR)
    orden = _crear(cliente, cabecera, con_ordenes)
    _recibir(cliente, cabecera, orden, (con_ordenes.sabana, 10, "20000"))

    _recibir(cliente, cabecera, orden, (con_ordenes.edredon, 5, "40000"))
    otra_vez = _recibir(cliente, cabecera, orden, (con_ordenes.edredon, 1, "40000"))

    estado = cliente.get(f"/api/compras/ordenes/{orden['id']}", headers=cabecera).json()
    assert estado["estado"] == "CERRADA"
    assert otra_vez.status_code == 422


def test_cerrar_y_cancelar_ordenes(
    cliente: TestClient, encabezados: Encabezados, con_ordenes: Escenario
) -> None:
    cabecera = encabezados(*COMPRADOR)
    motivo = {"motivo": "El proveedor ya no tiene más"}
    a_medias = _crear(cliente, cabecera, con_ordenes)
    _recibir(cliente, cabecera, a_medias, (con_ordenes.sabana, 10, "20000"))
    sin_recibir = _crear(cliente, cabecera, con_ordenes)

    no_se_cancela = cliente.post(
        f"/api/compras/ordenes/{a_medias['id']}/cancelar", json=motivo, headers=cabecera
    )
    cerrada = cliente.post(
        f"/api/compras/ordenes/{a_medias['id']}/cerrar", json=motivo, headers=cabecera
    ).json()
    cancelada = cliente.post(
        f"/api/compras/ordenes/{sin_recibir['id']}/cancelar", json=motivo, headers=cabecera
    ).json()

    assert no_se_cancela.status_code == 422
    assert cerrada["estado"] == "CERRADA"
    assert cancelada["estado"] == "CANCELADA"


def test_el_flete_tambien_se_reparte_por_unidades(
    cliente: TestClient, encabezados: Encabezados, con_ordenes: Escenario
) -> None:
    cabecera = encabezados(*COMPRADOR)
    orden = _crear(cliente, cabecera, con_ordenes)

    recepcion = cliente.post(
        f"/api/compras/ordenes/{orden['id']}/recepciones",
        json={
            "transporte": "30000",
            "reparto_flete": "POR_UNIDADES",
            "items": [
                {
                    "variante_id": str(con_ordenes.sabana.id),
                    "cantidad": 10,
                    "costo_unitario": "20000",
                },
                {
                    "variante_id": str(con_ordenes.edredon.id),
                    "cantidad": 5,
                    "costo_unitario": "40000",
                },
            ],
        },
        headers=cabecera,
    ).json()

    # 30.000 entre 15 unidades: 2.000 a cada una, sin importar su valor
    assert [i["costo_unitario_final"] for i in recepcion["items"]] == ["22000.00", "42000.00"]
    assert recepcion["flete_pct"] == "7.5"


def test_resumen_de_compras(
    cliente: TestClient, encabezados: Encabezados, con_ordenes: Escenario
) -> None:
    cabecera = encabezados(*COMPRADOR)
    orden = _crear(cliente, cabecera, con_ordenes)
    _recibir(cliente, cabecera, orden, (con_ordenes.sabana, 10, "20000"))

    resumen = cliente.get("/api/compras/resumen", headers=cabecera).json()

    assert resumen["comprado_mes"] == "240000.00"
    assert resumen["flete_mes_pct"] == "20.0"
    assert resumen["ordenes_abiertas"] == 1
    assert resumen["pendiente_por_recibir"] == "200000.00"


# --- Sugerencias ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("datos", "estado", "cantidad"),
    [
        # Se vendieron 32 en 8 semanas (4 por semana): para 3 semanas más el mínimo de 2
        (Datos(0, 2, 0, 32, 6), EstadoSugerencia.AGOTADO, 14),
        (Datos(3, 2, 0, 32, 1), EstadoSugerencia.POR_AGOTARSE, 11),
        (Datos(3, 2, 8, 32, 1), EstadoSugerencia.POR_AGOTARSE, 3),
        (Datos(1, 5, 0, 0, None), EstadoSugerencia.BAJO_MINIMO, 4),
        (Datos(1, 5, 0, 0, 94), EstadoSugerencia.ESTANCADO, 0),
        (Datos(40, 2, 0, 32, 1), None, 0),
    ],
    ids=[
        "agotado",
        "se acaba pronto",
        "descuenta lo que viene",
        "bajo el mínimo sin historia",
        "estancado no se pide",
        "con stock suficiente",
    ],
)
def test_regla_de_sugerencia(datos: Datos, estado: EstadoSugerencia | None, cantidad: int) -> None:
    resultado, sugerido, _ = calcular(datos)

    assert (resultado, sugerido) == (estado, cantidad)


def test_la_razon_explica_las_ventas_perdidas() -> None:
    _, _, razon = calcular(Datos(0, 2, 0, 32, 6))

    assert razon == "Agotado hace 6 días: ventas no realizadas estimadas en 3 unidades"


def test_sugerencias_sugiere_al_ultimo_proveedor(
    cliente: TestClient, encabezados: Encabezados, con_ordenes: Escenario
) -> None:
    cabecera = encabezados(*COMPRADOR)
    con_ordenes.sabana.stock_minimo = 20
    orden = _crear(cliente, cabecera, con_ordenes)
    _recibir(cliente, cabecera, orden, (con_ordenes.sabana, 10, "20000"))

    sugerencias = cliente.get(
        f"/api/compras/sugerencias?sede_id={con_ordenes.sede.id}", headers=cabecera
    ).json()

    sabana = next(s for s in sugerencias if s["sku"] == "SAB-001-01")
    assert sabana["estado"] == "BAJO_MINIMO"
    assert sabana["cantidad_sugerida"] == 10
    assert sabana["proveedor"] == "Samytex"
    assert sabana["costo_estimado"] == "200000.00"
