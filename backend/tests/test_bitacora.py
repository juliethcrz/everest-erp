import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from everest_api.modulos.nucleo.modelos import Secuencia
from everest_api.modulos.ventas.modelos import EstadoVenta, Venta
from tests.conftest import Encabezados
from tests.test_documentos import CAJERA
from tests.test_documentos import rosa as rosa  # noqa: F401  (fixture)
from tests.test_ventas import Local, _vender, _venta
from tests.test_ventas import local as local  # noqa: F401  (fixture)

ADMIN = (*CAJERA, "bitacora.ver", "ventas.anular", "cartera.eliminar_abono")


@pytest.fixture(autouse=True)
def secuencias(sesion: Session) -> None:
    sesion.add(Secuencia(codigo="DEVOLUCION_VENTA", prefijo="DVV"))
    sesion.flush()


def _bitacora(cliente: TestClient, cabecera: dict[str, str], filtro: str = "") -> Any:
    respuesta = cliente.get(f"/api/bitacora?{filtro}", headers=cabecera)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def _registro(cliente: TestClient, cabecera: dict[str, str], entidad: str, accion: str) -> Any:
    pagina = _bitacora(cliente, cabecera, f"entidad={entidad}&accion={accion}")
    return pagina["elementos"][0]


def _revertir(cliente: TestClient, cabecera: dict[str, str], registro_id: int, **extra: Any) -> Any:
    return cliente.post(
        f"/api/bitacora/{registro_id}/revertir",
        json={"motivo": "Se registró por error"} | extra,
        headers=cabecera,
    )


def _abonar(cliente: TestClient, cabecera: dict[str, str], persona: Any, valor: str) -> Any:
    return cliente.post(
        "/api/cartera/abonos",
        json={"cliente_id": str(persona.id), "valor": valor, "medio_pago": "NEQUI"},
        headers=cabecera | {"Idempotency-Key": str(uuid.uuid4())},
    ).json()


def _deuda(cliente: TestClient, cabecera: dict[str, str], persona: Any) -> str:
    estado = cliente.get(f"/api/cartera/clientes/{persona.id}", headers=cabecera).json()
    return str(estado["deuda"])


def test_revertir_una_venta_desde_la_bitacora(
    cliente: TestClient, encabezados: Encabezados, local: Local, sesion: Session
) -> None:
    cabecera = encabezados(*ADMIN)
    venta = _vender(cliente, cabecera, _venta(local, (local.edredon, 1, 0))).json()

    registro = _registro(cliente, cabecera, "Venta", "CREAR")
    revertida = _revertir(cliente, cabecera, registro["id"])
    despues = _registro(cliente, cabecera, "Venta", "CREAR")

    assert registro["descripcion"] == f"Creó la venta {venta['numero']} por $200.000"
    assert registro["reversion"] == {
        "etiqueta": "Anular la venta",
        "permiso": "ventas.anular",
        "disponible": True,
        "motivo_no_disponible": None,
    }
    assert revertida.status_code == 200, revertida.text
    assert revertida.json()["resultado"] == f"La venta {venta['numero']} quedó anulada"
    anulada = sesion.get(Venta, uuid.UUID(venta["id"]))
    assert anulada is not None
    assert anulada.estado == EstadoVenta.ANULADA
    assert despues["reversion"]["disponible"] is False
    assert despues["reversion"]["motivo_no_disponible"] == "La venta ya está anulada"
    # La anulación deja su propio rastro, como si se hubiera hecho desde Ventas
    assert _registro(cliente, cabecera, "Venta", "ANULAR")["entidad_id"] == venta["id"]
    assert _revertir(cliente, cabecera, registro["id"]).status_code == 422


def test_eliminar_y_restaurar_un_abono_desde_la_bitacora(
    cliente: TestClient, encabezados: Encabezados, local: Local, rosa: Any
) -> None:
    cabecera = encabezados(*ADMIN)
    _vender(
        cliente,
        cabecera,
        _venta(
            local,
            (local.edredon, 1, 0),
            cliente_id=str(rosa.id),
            forma_pago="CREDITO",
            medio_pago=None,
        ),
    )
    _abonar(cliente, cabecera, rosa, "50000")

    creado = _registro(cliente, cabecera, "ReciboPago", "CREAR")
    _revertir(cliente, cabecera, creado["id"])
    deuda_sin_abono = _deuda(cliente, cabecera, rosa)
    eliminado = _registro(cliente, cabecera, "ReciboPago", "ELIMINAR")
    _revertir(cliente, cabecera, eliminado["id"])

    assert creado["descripcion"].startswith("Creó el abono RC-")
    assert deuda_sin_abono == "200000.00"  # la deuda volvió a como estaba
    assert eliminado["reversion"]["etiqueta"] == "Restaurar el abono"
    assert _deuda(cliente, cabecera, rosa) == "150000.00"


def test_sin_el_permiso_de_la_anulacion_no_se_revierte(
    cliente: TestClient, encabezados: Encabezados, local: Local
) -> None:
    _vender(cliente, encabezados(*CAJERA), _venta(local, (local.edredon, 1, 0)))
    solo_mirar = encabezados("bitacora.ver")

    registro = _registro(cliente, solo_mirar, "Venta", "CREAR")
    respuesta = _revertir(cliente, solo_mirar, registro["id"])

    assert registro["reversion"]["disponible"] is False
    assert (
        registro["reversion"]["motivo_no_disponible"] == "No cuenta con permiso para esta reversión"
    )
    assert respuesta.status_code == 422


def test_lo_que_no_se_revierte_solo_se_consulta(
    cliente: TestClient, encabezados: Encabezados, local: Local
) -> None:
    cabecera = encabezados(*ADMIN)
    _vender(cliente, cabecera, _venta(local, (local.edredon, 1, 0)))
    cliente.patch(
        "/api/configuracion",
        json={"meta_ventas_mensual": "9000000"},
        headers=encabezados("configuracion.gestionar", "bitacora.ver"),
    )

    registro = _registro(cliente, cabecera, "Empresa", "ACTUALIZAR")
    filtros = cliente.get("/api/bitacora/filtros", headers=cabecera).json()

    assert registro["reversion"] is None
    assert registro["descripcion"] == "Modificó los datos de la empresa"
    assert registro["despues"] == {"meta_ventas_mensual": "9000000.00"}
    assert _revertir(cliente, cabecera, registro["id"]).status_code == 422
    assert {"Empresa", "Venta"} <= set(filtros["entidades"])


def test_sin_permiso_no_se_ve(cliente: TestClient, encabezados: Encabezados) -> None:
    assert cliente.get("/api/bitacora", headers=encabezados(*CAJERA)).status_code == 403
