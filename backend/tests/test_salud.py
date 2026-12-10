from fastapi.testclient import TestClient

from everest_api.main import app

cliente = TestClient(app)


def test_salud_responde_ok() -> None:
    respuesta = cliente.get("/salud")

    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": "ok"}
