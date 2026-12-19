"""Módulos activables (RF-004) y reinicio del sistema con respaldo (RF-068)."""

import io
import json
import uuid
import zipfile
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from everest_api.core.almacenamiento import AlmacenLocal
from everest_api.core.seguridad import crear_token_acceso
from everest_api.modelos import Base
from everest_api.modulos.adjuntos import servicio as adjuntos
from everest_api.modulos.inventario.modelos import Lote
from everest_api.modulos.nucleo.modelos import RegistroAuditoria, Secuencia
from everest_api.modulos.sistema import reinicio
from everest_api.modulos.sistema.reinicio import MAESTROS, OPERATIVAS, SE_CONSERVAN
from tests.conftest import CrearUsuario, Encabezados
from tests.test_adjuntos import PDF, foto, subir
from tests.test_ventas import DUENA, Local, _vender, _venta
from tests.test_ventas import local as local  # noqa: F401  (fixture)

CLAVE = "clave-de-la-duena-123"
ADMIN = (*DUENA, "sistema.reiniciar", "configuracion.gestionar", "compras.registrar")


@pytest.fixture(autouse=True)
def almacen(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AlmacenLocal:
    local_ = AlmacenLocal(str(tmp_path))
    monkeypatch.setattr(adjuntos, "obtener_almacen", lambda: local_)
    monkeypatch.setattr(reinicio, "obtener_almacen", lambda: local_)
    return local_


@pytest.fixture
def duena(crear_usuario: CrearUsuario) -> dict[str, str]:
    usuario = crear_usuario(correo="duena@everest.test", contrasena=CLAVE, permisos=ADMIN)
    token = crear_token_acceso(usuario.id, usuario.version_token)  # type: ignore[attr-defined]
    return {"Authorization": f"Bearer {token}"}


def reiniciar(
    cliente: TestClient,
    cabecera: dict[str, str],
    conservar: bool = True,
    confirmacion: str = "BORRAR",
    contrasena: str = CLAVE,
) -> Any:
    return cliente.post(
        "/api/sistema/reiniciar",
        json={
            "confirmacion": confirmacion,
            "contrasena": contrasena,
            "conservar_maestros": conservar,
        },
        headers=cabecera,
    )


def filas(sesion: Session, tabla: str) -> int:
    return reinicio.total_de_filas(sesion, tabla)


# --- Reinicio -----------------------------------------------------------------------


def test_cada_tabla_esta_clasificada_una_sola_vez() -> None:
    todas = set(Base.metadata.tables)
    grupos = [SE_CONSERVAN, MAESTROS, OPERATIVAS]

    assert set().union(*grupos) == todas, "Hay tablas sin decidir si el reinicio las borra"
    assert sum(len(g) for g in grupos) == len(todas), "Una tabla está en dos grupos"


@pytest.mark.parametrize("conservar", [True, False])
def test_ninguna_tabla_que_queda_apunta_a_una_que_se_borra(conservar: bool) -> None:
    assert reinicio.tablas_a_borrar(conservar)


def test_reiniciar_conservando_catalogo_y_clientes(
    cliente: TestClient, duena: dict[str, str], local: Local, sesion: Session
) -> None:
    assert _vender(cliente, duena, _venta(local, (local.edredon, 1, 0))).status_code == 201

    respuesta = reiniciar(cliente, duena, conservar=True)

    assert respuesta.status_code == 200
    resultado = respuesta.json()
    assert resultado["borrados"]["ventas"] == 1
    assert filas(sesion, "ventas") == filas(sesion, "lotes") == 0
    assert filas(sesion, "productos") == 2
    assert filas(sesion, "terceros") == 1
    assert filas(sesion, "usuarios") >= 1
    sesion.expire_all()
    venta = sesion.scalars(select(Secuencia).where(Secuencia.codigo == "VENTA")).one()
    assert venta.siguiente == 1


def test_reiniciar_todo_deja_usuarios_configuracion_y_logo(
    cliente: TestClient, duena: dict[str, str], local: Local, sesion: Session
) -> None:
    subir(cliente, duena, foto(300, 300, "PNG"), "logo.png", entidad="EMPRESA")

    respuesta = reiniciar(cliente, duena, conservar=False)

    assert respuesta.status_code == 200
    assert filas(sesion, "productos") == filas(sesion, "terceros") == 0
    assert filas(sesion, "usuarios") >= 1
    assert filas(sesion, "empresa") == 1
    assert adjuntos.logo(sesion) is not None


def test_el_respaldo_trae_lo_borrado_y_nada_secreto(
    cliente: TestClient, duena: dict[str, str], local: Local
) -> None:
    _vender(cliente, duena, _venta(local, (local.edredon, 1, 0)))
    respaldo = reiniciar(cliente, duena, conservar=False).json()["respaldo"]

    descarga = cliente.get(f"/api/adjuntos/{respaldo['id']}/archivo", headers=duena)

    assert descarga.status_code == 200
    with zipfile.ZipFile(io.BytesIO(descarga.content)) as zip_:
        nombres = set(zip_.namelist())
        ventas = zip_.read("ventas.csv").decode("utf-8-sig").splitlines()
        manifiesto = json.loads(zip_.read("manifiesto.json"))
        todo = b"".join(zip_.read(n) for n in nombres)
    assert {"ventas.csv", "productos.csv", "terceros.csv", "manifiesto.json"} <= nombres
    assert "usuarios.csv" not in nombres
    assert len(ventas) == 2  # encabezado y la venta
    assert manifiesto["filas"]["ventas"] == 1
    assert b"hash_contrasena" not in todo and b"$argon2" not in todo
    listado = cliente.get("/api/sistema/respaldos", headers=duena).json()
    assert [r["id"] for r in listado] == [respaldo["id"]]


def test_despues_de_reiniciar_los_consecutivos_empiezan_de_nuevo(
    cliente: TestClient, duena: dict[str, str], local: Local, sesion: Session
) -> None:
    for _ in range(2):
        _vender(cliente, duena, _venta(local, (local.sabana, 1, 0)))
    reiniciar(cliente, duena, conservar=True)
    # El inventario se borró con el reinicio: entra mercancía nueva para poder vender
    sesion.add(
        Lote(
            variante_id=local.sabana.id,
            sede_id=local.sede.id,
            fecha_entrada=datetime.now(UTC),
            costo_unitario=Decimal(40000),
            cantidad_inicial=5,
            cantidad_disponible=5,
            origen_tipo="PRUEBA",
        )
    )
    sesion.flush()

    nueva = _vender(cliente, duena, _venta(local, (local.sabana, 1, 0)))

    assert nueva.status_code == 201
    assert nueva.json()["numero"] == "VTA-000001"


def test_los_soportes_de_gastos_se_borran_con_sus_registros(
    cliente: TestClient, duena: dict[str, str], local: Local, sesion: Session
) -> None:
    from everest_api.modulos.adjuntos.modelos import Adjunto, EntidadAdjunto

    sesion.add(
        Adjunto(
            entidad=EntidadAdjunto.GASTO,
            entidad_id=uuid.uuid4(),
            nombre="f.pdf",
            tipo="application/pdf",
            tamano=len(PDF),
            sha256="0" * 64,
            clave=f"gasto/{uuid.uuid4()}/{uuid.uuid4()}.pdf",
        )
    )
    sesion.flush()

    resultado = reiniciar(cliente, duena).json()

    assert resultado["borrados"]["adjuntos"] == 1
    restantes = sesion.scalars(select(Adjunto).where(Adjunto.entidad == EntidadAdjunto.GASTO)).all()
    assert restantes == []


@pytest.mark.parametrize(
    ("confirmacion", "contrasena", "mensaje"),
    [
        ("borrar", CLAVE, "BORRAR"),
        ("SI", CLAVE, "BORRAR"),
        ("BORRAR", "otra-clave-cualquiera", "contraseña"),
    ],
)
def test_sin_confirmar_no_se_borra_nada(
    cliente: TestClient,
    duena: dict[str, str],
    local: Local,
    sesion: Session,
    confirmacion: str,
    contrasena: str,
    mensaje: str,
) -> None:
    _vender(cliente, duena, _venta(local, (local.edredon, 1, 0)))

    respuesta = reiniciar(cliente, duena, confirmacion=confirmacion, contrasena=contrasena)

    assert respuesta.status_code == 422
    assert mensaje in respuesta.json()["detail"]
    assert filas(sesion, "ventas") == 1


def test_si_el_respaldo_falla_no_se_borra_nada(
    cliente: TestClient,
    duena: dict[str, str],
    local: Local,
    sesion: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _vender(cliente, duena, _venta(local, (local.edredon, 1, 0)))

    class AlmacenCaido(AlmacenLocal):
        def guardar(self, clave: str, contenido: bytes, tipo: str) -> None:
            raise OSError("sin conexión con el almacén")

    monkeypatch.setattr(reinicio, "obtener_almacen", lambda: AlmacenCaido("/nada"))

    with pytest.raises(OSError):
        reiniciar(cliente, duena)
    sesion.rollback()
    assert filas(sesion, "ventas") == 1


def test_queda_en_la_auditoria(
    cliente: TestClient, duena: dict[str, str], local: Local, sesion: Session
) -> None:
    reiniciar(cliente, duena)

    registro = sesion.scalars(
        select(RegistroAuditoria).where(RegistroAuditoria.accion == "REINICIAR")
    ).one()
    assert registro.usuario_correo == "duena@everest.test"
    assert registro.despues is not None
    assert registro.despues["respaldo_sha256"]


def test_sin_permiso_no_se_reinicia_ni_se_descarga_el_respaldo(
    cliente: TestClient, duena: dict[str, str], encabezados: Encabezados, local: Local
) -> None:
    respaldo = reiniciar(cliente, duena).json()["respaldo"]
    vendedora = encabezados(*DUENA)

    assert reiniciar(cliente, vendedora).status_code == 403
    descarga = cliente.get(f"/api/adjuntos/{respaldo['id']}/archivo", headers=vendedora)
    assert descarga.status_code == 403


def test_nadie_sube_un_respaldo_a_mano(cliente: TestClient, duena: dict[str, str]) -> None:
    assert subir(cliente, duena, PDF, "r.pdf", entidad="RESPALDO").status_code == 422


# --- Módulos ------------------------------------------------------------------------


def test_todos_los_modulos_vienen_encendidos(cliente: TestClient, encabezados: Encabezados) -> None:
    modulos = cliente.get("/api/sistema/modulos", headers=encabezados("ventas.crear")).json()

    assert {m["codigo"] for m in modulos} == {
        "CARTERA",
        "ANALITICA",
        "PLANEACION",
        "DOCUMENTOS",
        "INTELIGENCIA",
    }
    assert all(m["activo"] for m in modulos)


def test_un_modulo_apagado_no_responde_y_se_puede_volver_a_prender(
    cliente: TestClient, encabezados: Encabezados
) -> None:
    admin = encabezados("modulos.gestionar", "cartera.ver")

    apagado = cliente.put("/api/sistema/modulos/CARTERA", json={"activo": False}, headers=admin)
    assert apagado.json()["activo"] is False
    respuesta = cliente.get("/api/cartera/resumen", headers=admin)
    assert respuesta.status_code == 403
    assert "Cartera" in respuesta.json()["detail"]

    cliente.put("/api/sistema/modulos/CARTERA", json={"activo": True}, headers=admin)
    assert cliente.get("/api/cartera/resumen", headers=admin).status_code == 200


def test_sin_cartera_solo_se_vende_de_contado(
    cliente: TestClient, encabezados: Encabezados, local: Local
) -> None:
    cliente.put(
        "/api/sistema/modulos/CARTERA",
        json={"activo": False},
        headers=encabezados("modulos.gestionar"),
    )
    cabecera = encabezados(*DUENA)

    credito = _vender(
        cliente,
        cabecera,
        _venta(local, (local.edredon, 1, 0), forma_pago="CREDITO", medio_pago=None),
    )
    contado = _vender(cliente, cabecera, _venta(local, (local.edredon, 1, 0)))

    assert credito.status_code == 422
    assert "Cartera" in credito.json()["detail"]
    assert contado.status_code == 201


def test_cambiar_modulos_pide_permiso_y_queda_auditado(
    cliente: TestClient, encabezados: Encabezados, sesion: Session
) -> None:
    sin_permiso = cliente.put(
        "/api/sistema/modulos/INTELIGENCIA",
        json={"activo": False},
        headers=encabezados("ventas.crear"),
    )
    assert sin_permiso.status_code == 403

    cliente.put(
        "/api/sistema/modulos/INTELIGENCIA",
        json={"activo": False},
        headers=encabezados("modulos.gestionar"),
    )

    registro = sesion.scalars(
        select(RegistroAuditoria).where(RegistroAuditoria.entidad == "Modulo")
    ).one()
    assert (registro.entidad_id, registro.accion) == ("INTELIGENCIA", "DESACTIVAR")
