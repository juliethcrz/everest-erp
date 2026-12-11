from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from everest_api.modulos.terceros.modelos import Tercero, TipoDocumento
from tests.conftest import Encabezados

GESTOR = ("terceros.ver", "terceros.gestionar")


def _samytex(**extra: Any) -> dict[str, Any]:
    return {
        "nombre": "Samytex",
        "tipo_documento": "NIT",
        "numero_documento": "900123456-1",
        "municipio_codigo": "11001",
        "dias_credito": 15,
    } | extra


def test_crear_y_buscar_proveedor(cliente: TestClient, encabezados: Encabezados) -> None:
    cabecera = encabezados(*GESTOR)

    creado = cliente.post("/api/proveedores", json=_samytex(), headers=cabecera)
    encontrado = cliente.get("/api/proveedores?buscar=900123", headers=cabecera).json()

    assert creado.status_code == 201
    assert encontrado["total"] == 1
    assert encontrado["elementos"][0]["dias_credito"] == 15


def test_no_permite_documentos_repetidos(cliente: TestClient, encabezados: Encabezados) -> None:
    cabecera = encabezados(*GESTOR)
    cliente.post("/api/proveedores", json=_samytex(), headers=cabecera)

    respuesta = cliente.post("/api/proveedores", json=_samytex(nombre="Otro"), headers=cabecera)

    assert respuesta.status_code == 409


def test_un_cliente_que_vende_se_marca_como_proveedor_sin_duplicarse(
    cliente: TestClient, encabezados: Encabezados, sesion: Session
) -> None:
    clienta = Tercero(
        nombre="Samytex",
        es_cliente=True,
        tipo_documento=TipoDocumento.NIT,
        numero_documento="900123456-1",
    )
    sesion.add(clienta)
    sesion.flush()

    respuesta = cliente.post("/api/proveedores", json=_samytex(), headers=encabezados(*GESTOR))

    assert respuesta.json()["id"] == str(clienta.id)
    assert clienta.es_cliente and clienta.es_proveedor


def test_un_nit_exige_numero(cliente: TestClient, encabezados: Encabezados) -> None:
    datos = _samytex(numero_documento=None)

    respuesta = cliente.post("/api/proveedores", json=datos, headers=encabezados(*GESTOR))

    assert respuesta.status_code == 422


def test_quien_solo_consulta_no_crea_proveedores(
    cliente: TestClient, encabezados: Encabezados
) -> None:
    respuesta = cliente.post(
        "/api/proveedores", json=_samytex(), headers=encabezados("terceros.ver")
    )

    assert respuesta.status_code == 403
