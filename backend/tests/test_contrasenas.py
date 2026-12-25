import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from everest_api.core.contrasenas import ContrasenaDebil, validar
from everest_api.modulos.nucleo.modelos import Usuario
from tests.conftest import CrearUsuario


@pytest.mark.parametrize(
    ("contrasena", "razon"),
    [
        ("corta123", "al menos 10"),
        ("1234567890", "uso frecuente"),
        ("Contraseña123", "uso frecuente"),
        ("zxzxzxzxzxzx", "repetir"),
        ("everestchiscas", "Everest"),
        ("martagomez2026", "el nombre"),
    ],
)
def test_rechaza_contrasenas_debiles(contrasena: str, razon: str) -> None:
    with pytest.raises(ContrasenaDebil, match=razon):
        validar(contrasena, correo="marta@everest.test", nombre="Marta Gómez")


def test_acepta_una_frase_larga_sin_simbolos() -> None:
    validar("mi gato duerme en la cama", correo="marta@everest.test", nombre="Marta Gómez")


def _ingresar(cliente: TestClient, clave: str) -> dict[str, str]:
    respuesta = cliente.post(
        "/api/auth/ingresar", json={"correo": "vendedora@everest.test", "contrasena": clave}
    )
    return {"Authorization": f"Bearer {respuesta.json()['token_acceso']}"}


@pytest.fixture
def usuario_nuevo(crear_usuario: CrearUsuario, sesion: Session) -> Usuario:
    usuario = crear_usuario(permisos=("catalogo.ver",))
    assert isinstance(usuario, Usuario)
    usuario.debe_cambiar_contrasena = True
    sesion.flush()
    return usuario


def test_en_el_primer_ingreso_solo_puede_cambiar_la_contrasena(
    cliente: TestClient, usuario_nuevo: Usuario
) -> None:
    cabecera = _ingresar(cliente, "clave-de-prueba-123")

    yo = cliente.get("/api/auth/yo", headers=cabecera).json()
    catalogo = cliente.get("/api/catalogo/categorias", headers=cabecera)

    assert yo["debe_cambiar_contrasena"] is True
    assert catalogo.status_code == 403
    assert "cambiar la contraseña" in catalogo.json()["detail"]


def test_cambiar_la_contrasena_cierra_las_sesiones_y_libera_el_acceso(
    cliente: TestClient, usuario_nuevo: Usuario
) -> None:
    vieja = _ingresar(cliente, "clave-de-prueba-123")

    respuesta = cliente.post(
        "/api/auth/contrasena",
        json={"actual": "clave-de-prueba-123", "nueva": "una frase que solo yo sé"},
        headers=vieja,
    )
    nueva = _ingresar(cliente, "una frase que solo yo sé")

    assert respuesta.status_code == 204
    assert cliente.get("/api/auth/yo", headers=vieja).status_code == 401
    assert cliente.get("/api/catalogo/categorias", headers=nueva).status_code == 200


@pytest.mark.parametrize(
    ("actual", "nueva", "estado"),
    [
        ("otra-clave-cualquiera", "una frase que solo yo sé", 400),
        ("clave-de-prueba-123", "1234567890", 422),
        ("clave-de-prueba-123", "clave-de-prueba-123", 422),
    ],
    ids=["actual incorrecta", "nueva débil", "nueva igual a la actual"],
)
def test_cambio_de_contrasena_invalido(
    cliente: TestClient, usuario_nuevo: Usuario, actual: str, nueva: str, estado: int
) -> None:
    respuesta = cliente.post(
        "/api/auth/contrasena",
        json={"actual": actual, "nueva": nueva},
        headers=_ingresar(cliente, "clave-de-prueba-123"),
    )

    assert respuesta.status_code == estado
