"""Las pruebas usan su propia base: nunca tocan la de desarrollo ni la de producción."""

import os
from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, insert
from sqlalchemy.orm import Session

from everest_api.core.config import Configuracion, obtener_configuracion

_config = Configuracion()  # type: ignore[call-arg]
if not _config.database_url_pruebas:
    raise RuntimeError("Define DATABASE_URL_PRUEBAS en el .env para correr las pruebas.")
if _config.database_url_pruebas == _config.database_url:
    raise RuntimeError("DATABASE_URL_PRUEBAS no puede ser la misma base de desarrollo.")

# Todo el código bajo prueba se conecta a la base de pruebas
os.environ["DATABASE_URL"] = _config.database_url_pruebas
os.environ["COOKIE_SEGURA"] = "false"  # TestClient usa HTTP
obtener_configuracion.cache_clear()


@pytest.fixture(scope="session")
def motor() -> Iterator[Engine]:
    from everest_api.modelos import Base

    motor = create_engine(obtener_configuracion().url_sqlalchemy)
    Base.metadata.drop_all(motor)
    Base.metadata.create_all(motor)
    # El catálogo DANE es parte de la base, como en producción, donde lo carga la migración
    from everest_api.modulos.territorio import catalogo
    from everest_api.modulos.territorio.modelos import Departamento, Municipio

    with motor.begin() as conexion:
        conexion.execute(insert(Departamento), catalogo.departamentos())
        conexion.execute(insert(Municipio), catalogo.municipios())
    # La empresa existe siempre: la crea la carga inicial y de ella salen los parámetros
    from everest_api.modulos.nucleo.modelos import Empresa

    with Session(motor) as sesion:
        sesion.add(Empresa(nombre="Everest D'Home"))
        sesion.commit()
    yield motor
    motor.dispose()


@pytest.fixture
def sesion(motor: Engine) -> Iterator[Session]:
    """Cada prueba corre dentro de una transacción que se deshace al final."""
    with motor.connect() as conexion:
        transaccion = conexion.begin()
        sesion = Session(
            bind=conexion, join_transaction_mode="create_savepoint", expire_on_commit=False
        )
        yield sesion
        sesion.close()
        transaccion.rollback()


@pytest.fixture
def cliente(sesion: Session) -> Iterator[TestClient]:
    from everest_api.core.base_datos import obtener_sesion
    from everest_api.main import app

    app.dependency_overrides[obtener_sesion] = lambda: sesion
    with TestClient(app) as cliente:
        yield cliente
    app.dependency_overrides.clear()


CrearUsuario = Callable[..., object]


@pytest.fixture
def crear_usuario(sesion: Session) -> CrearUsuario:
    from sqlalchemy import select

    from everest_api.core.seguridad import hashear_contrasena
    from everest_api.modulos.nucleo.modelos import Permiso, Rol, Usuario

    def obtener_permiso(codigo: str) -> Permiso:
        existente = sesion.scalars(select(Permiso).where(Permiso.codigo == codigo)).first()
        return existente or Permiso(codigo=codigo, descripcion=codigo)

    def crear(
        correo: str = "vendedora@everest.test",
        contrasena: str = "clave-de-prueba-123",
        permisos: tuple[str, ...] = ("ventas.crear",),
    ) -> Usuario:
        rol = Rol(nombre=f"Rol de {correo}", permisos=[obtener_permiso(c) for c in permisos])
        usuario = Usuario(
            correo=correo,
            hash_contrasena=hashear_contrasena(contrasena),
            nombre="Usuaria de prueba",
            roles=[rol],
        )
        sesion.add(usuario)
        sesion.flush()
        return usuario

    return crear


Encabezados = Callable[..., dict[str, str]]


@pytest.fixture
def encabezados(crear_usuario: CrearUsuario) -> Encabezados:
    """Crea un usuario con los permisos pedidos y devuelve su cabecera de autorización."""
    from everest_api.core.seguridad import crear_token_acceso

    contador = iter(range(1, 1000))

    def generar(*permisos: str) -> dict[str, str]:
        usuario = crear_usuario(correo=f"usuario{next(contador)}@everest.test", permisos=permisos)
        token = crear_token_acceso(usuario.id, usuario.version_token)  # type: ignore[attr-defined]
        return {"Authorization": f"Bearer {token}"}

    return generar


@pytest.fixture(autouse=True)
def correo_sin_envio(monkeypatch: pytest.MonkeyPatch) -> None:
    """Las pruebas nunca envían correos, aunque el .env local tenga Brevo configurado."""
    from everest_api.core.config import obtener_configuracion

    monkeypatch.setattr(obtener_configuracion(), "correo_modo", "registro")
