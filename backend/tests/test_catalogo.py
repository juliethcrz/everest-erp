from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from everest_api.modulos.nucleo.modelos import RegistroAuditoria
from tests.conftest import Encabezados

GESTOR = ("catalogo.ver", "catalogo.gestionar")


@pytest.fixture
def categoria(cliente: TestClient, encabezados: Encabezados) -> dict[str, Any]:
    respuesta = cliente.post(
        "/api/catalogo/categorias",
        json={"nombre": "Sábanas", "prefijo": "SAB"},
        headers=encabezados(*GESTOR),
    )
    assert respuesta.status_code == 201
    return respuesta.json()  # type: ignore[no-any-return]


def _producto(categoria_id: str, codigo: str = "SAB-001") -> dict[str, Any]:
    return {
        "codigo": codigo,
        "nombre": "Juego de sábanas 180 hilos",
        "marca": "Samytex",
        "categoria_id": categoria_id,
        "variantes": [
            {"atributos": {"color": "Azul", "tamano": "Doble"}, "precio_venta": "89000"},
            {"atributos": {"color": "Gris", "tamano": "Queen"}, "precio_venta": "109000"},
        ],
    }


def test_crear_producto_con_variantes_genera_los_sku(
    cliente: TestClient, encabezados: Encabezados, categoria: dict[str, Any]
) -> None:
    respuesta = cliente.post(
        "/api/catalogo/productos", json=_producto(categoria["id"]), headers=encabezados(*GESTOR)
    )

    assert respuesta.status_code == 201
    variantes = respuesta.json()["variantes"]
    assert sorted(v["sku"] for v in variantes) == ["SAB-001-01", "SAB-001-02"]
    assert {v["precio_venta"] for v in variantes} == {"89000.00", "109000.00"}


def test_no_permite_codigos_de_producto_repetidos(
    cliente: TestClient, encabezados: Encabezados, categoria: dict[str, Any]
) -> None:
    cabecera = encabezados(*GESTOR)
    cliente.post("/api/catalogo/productos", json=_producto(categoria["id"]), headers=cabecera)

    respuesta = cliente.post(
        "/api/catalogo/productos", json=_producto(categoria["id"]), headers=cabecera
    )

    assert respuesta.status_code == 409


def test_rechaza_precios_negativos(
    cliente: TestClient, encabezados: Encabezados, categoria: dict[str, Any]
) -> None:
    datos = _producto(categoria["id"])
    datos["variantes"][0]["precio_venta"] = "-1"

    respuesta = cliente.post("/api/catalogo/productos", json=datos, headers=encabezados(*GESTOR))

    assert respuesta.status_code == 422


def test_quien_solo_consulta_no_puede_crear(
    cliente: TestClient, encabezados: Encabezados, categoria: dict[str, Any]
) -> None:
    respuesta = cliente.post(
        "/api/catalogo/productos",
        json=_producto(categoria["id"]),
        headers=encabezados("catalogo.ver"),
    )

    assert respuesta.status_code == 403


def test_buscar_encuentra_por_nombre_marca_o_sku(
    cliente: TestClient, encabezados: Encabezados, categoria: dict[str, Any]
) -> None:
    cabecera = encabezados(*GESTOR)
    cliente.post("/api/catalogo/productos", json=_producto(categoria["id"]), headers=cabecera)
    otro = _producto(categoria["id"], codigo="SAB-002") | {"nombre": "Sábana infantil"}
    otro["marca"] = "Cannon"
    cliente.post("/api/catalogo/productos", json=otro, headers=cabecera)

    for termino, esperados in [("samytex", 1), ("SAB-002-01", 1), ("sábana", 2)]:
        respuesta = cliente.get(f"/api/catalogo/productos?buscar={termino}", headers=cabecera)
        assert respuesta.json()["total"] == esperados, termino


def test_cambio_de_precio_queda_auditado(
    cliente: TestClient, encabezados: Encabezados, categoria: dict[str, Any], sesion: Session
) -> None:
    cabecera = encabezados(*GESTOR)
    producto = cliente.post(
        "/api/catalogo/productos", json=_producto(categoria["id"]), headers=cabecera
    ).json()
    variante_id = producto["variantes"][0]["id"]

    respuesta = cliente.patch(
        f"/api/catalogo/variantes/{variante_id}", json={"precio_venta": "95000"}, headers=cabecera
    )

    assert respuesta.json()["precio_venta"] == "95000.00"
    registro = sesion.scalars(
        select(RegistroAuditoria).where(RegistroAuditoria.entidad_id == variante_id)
    ).one()
    assert registro.antes == {"precio_venta": "89000.00"}
    assert registro.despues == {"precio_venta": "95000.00"}


def test_producto_inexistente_responde_404(cliente: TestClient, encabezados: Encabezados) -> None:
    respuesta = cliente.get(
        "/api/catalogo/productos/00000000-0000-0000-0000-000000000000",
        headers=encabezados("catalogo.ver"),
    )

    assert respuesta.status_code == 404


def test_cada_cambio_de_precio_queda_en_el_historial(
    cliente: TestClient, encabezados: Encabezados, categoria: dict[str, Any]
) -> None:
    cabecera = encabezados(*GESTOR)
    producto = cliente.post(
        "/api/catalogo/productos", json=_producto(categoria["id"]), headers=cabecera
    ).json()
    variante_id = producto["variantes"][0]["id"]
    for precio in ("95000", "99000"):
        cliente.patch(
            f"/api/catalogo/variantes/{variante_id}",
            json={"precio_venta": precio},
            headers=cabecera,
        )

    historial = cliente.get(
        f"/api/catalogo/variantes/{variante_id}/precios", headers=cabecera
    ).json()

    assert [(h["precio_anterior"], h["precio_nuevo"]) for h in historial] == [
        ("95000.00", "99000.00"),
        ("89000.00", "95000.00"),
        (None, "89000.00"),
    ]
    assert historial[0]["responsable_nombre"] == "Usuaria de prueba"
