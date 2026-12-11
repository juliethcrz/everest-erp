from fastapi.testclient import TestClient

from tests.conftest import Encabezados


def test_lista_los_33_departamentos(cliente: TestClient, encabezados: Encabezados) -> None:
    departamentos = cliente.get(
        "/api/territorio/departamentos", headers=encabezados("ventas.crear")
    ).json()

    assert len(departamentos) == 33
    assert {"codigo": "15", "nombre": "Boyacá"} in departamentos


def test_municipios_por_departamento(cliente: TestClient, encabezados: Encabezados) -> None:
    municipios = cliente.get(
        "/api/territorio/municipios?departamento=15&limite=200", headers=encabezados()
    ).json()

    nombres = {m["nombre"] for m in municipios}
    assert {"Chiscas", "Tunja", "El Cocuy", "Güicán de la Sierra"} <= nombres
    assert all(m["departamento_codigo"] == "15" for m in municipios)


def test_buscar_municipio_sin_tildes(cliente: TestClient, encabezados: Encabezados) -> None:
    municipios = cliente.get(
        "/api/territorio/municipios?buscar=bogota", headers=encabezados()
    ).json()

    assert [m["codigo"] for m in municipios] == ["11001"]
    assert municipios[0]["latitud"] == "4.60971"


def test_exige_sesion(cliente: TestClient) -> None:
    assert cliente.get("/api/territorio/departamentos").status_code == 401
