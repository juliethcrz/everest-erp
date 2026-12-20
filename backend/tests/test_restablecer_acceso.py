"""Recuperar el acceso de administración desde la consola."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from everest_api.core.contrasenas import ContrasenaDebil
from everest_api.modulos.nucleo.modelos import RegistroAuditoria, Rol, Usuario
from everest_api.restablecer_acceso import administradores, restablecer
from tests.conftest import CrearUsuario

NUEVA = "una-clave-nueva-y-larga"


@pytest.fixture
def admin(crear_usuario: CrearUsuario, sesion: Session) -> Usuario:
    crear_usuario(correo="duena@everest.test")
    usuario = sesion.scalars(select(Usuario).where(Usuario.correo == "duena@everest.test")).one()
    usuario.roles = [Rol(nombre="Administrador")]
    sesion.flush()
    return usuario


def test_lista_solo_a_los_administradores(
    admin: Usuario, crear_usuario: CrearUsuario, sesion: Session
) -> None:
    crear_usuario(correo="vendedora@everest.test")

    assert [u.correo for u in administradores(sesion)] == ["duena@everest.test"]


def test_la_contrasena_nueva_sirve_y_la_cuenta_queda_desbloqueada(
    admin: Usuario, sesion: Session, cliente: TestClient
) -> None:
    admin.bloqueado_hasta = datetime.now(UTC) + timedelta(minutes=15)
    version = admin.version_token
    sesion.flush()

    restablecer(sesion, "  Duena@Everest.test ", NUEVA)
    sesion.flush()

    assert admin.bloqueado_hasta is None
    assert admin.version_token == version + 1
    ingreso = cliente.post(
        "/api/auth/ingresar", json={"correo": "duena@everest.test", "contrasena": NUEVA}
    )
    assert ingreso.status_code == 200
    registro = sesion.scalars(
        select(RegistroAuditoria).where(RegistroAuditoria.accion == "RESTABLECER_DESDE_CONSOLA")
    ).one()
    assert registro.usuario_correo == "duena@everest.test"


def test_cumple_las_reglas_de_contrasena(admin: Usuario, sesion: Session) -> None:
    with pytest.raises(ContrasenaDebil):
        restablecer(sesion, "duena@everest.test", "123456")


def test_un_correo_que_no_existe_no_cambia_nada(admin: Usuario, sesion: Session) -> None:
    with pytest.raises(LookupError):
        restablecer(sesion, "nadie@everest.test", NUEVA)
