import uuid
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from everest_api.modulos.cartera.modelos import CuentaPorCobrar, EstadoCuenta
from everest_api.modulos.cartera.servicio import hoy
from everest_api.modulos.inventario.modelos import Lote
from everest_api.modulos.nucleo.modelos import Secuencia
from everest_api.modulos.terceros.modelos import Tercero
from tests.conftest import Encabezados
from tests.test_ventas import VENDEDOR, Local, _disponible, _vender, _venta
from tests.test_ventas import local as local  # noqa: F401  (fixture)

CAJERA = (*VENDEDOR, "cartera.ver", "cartera.abonar", "ventas.anular")
ADMIN = (*CAJERA, "costos.ver", "cartera.exceder_cupo")


@pytest.fixture
def marta(sesion: Session, local: Local) -> Tercero:
    sesion.add_all(
        [
            Secuencia(codigo="RECIBO", prefijo="RC"),
            Secuencia(codigo="DEVOLUCION_VENTA", prefijo="DVV"),
        ]
    )
    cliente = Tercero(
        nombre="Marta Gómez",
        es_cliente=True,
        numero_documento="1052345678",
        cupo_credito=Decimal(500000),
        dias_credito=30,
    )
    sesion.add(cliente)
    sesion.flush()
    return cliente


def _a_credito(local: Local, cliente: Tercero, unidades: int = 2) -> dict[str, Any]:
    return _venta(
        local,
        (local.edredon, unidades, 0),
        forma_pago="CREDITO",
        cliente_id=str(cliente.id),
        medio_pago=None,
    )


def _abonar(
    cliente: TestClient, cabecera: dict[str, str], persona: Tercero, valor: str, clave: str = ""
) -> Any:
    return cliente.post(
        "/api/cartera/abonos",
        json={"cliente_id": str(persona.id), "valor": valor, "medio_pago": "NEQUI"},
        headers=cabecera | {"Idempotency-Key": clave or str(uuid.uuid4())},
    )


def _devolver(
    cliente: TestClient, cabecera: dict[str, str], venta: Any, local: Local, n: int, forma: str
) -> Any:
    return cliente.post(
        f"/api/ventas/{venta['id']}/devoluciones",
        json={
            "motivo": "No le sirvió para la cama",
            "forma_reintegro": forma,
            "items": [{"variante_id": str(local.edredon.id), "cantidad": n}],
        },
        headers=cabecera,
    )


def _saldo_a_favor(cliente: TestClient, cabecera: dict[str, str], persona: Tercero) -> str:
    estado = cliente.get(f"/api/cartera/clientes/{persona.id}", headers=cabecera).json()
    return estado["saldo_a_favor"]  # type: ignore[no-any-return]


# --- Venta a crédito ------------------------------------------------------------------


def test_credito_dentro_del_cupo_abre_la_cuenta(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero, sesion: Session
) -> None:
    respuesta = _vender(cliente, encabezados(*CAJERA), _a_credito(local, marta))

    assert respuesta.status_code == 201
    cuenta = sesion.scalars(select(CuentaPorCobrar)).one()
    assert cuenta.saldo == Decimal(400000)
    assert cuenta.fecha_vencimiento == hoy().date() + timedelta(days=30)


def test_sin_cupo_asignado_solo_se_vende_de_contado(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero
) -> None:
    marta.cupo_credito = None

    respuesta = _vender(cliente, encabezados(*CAJERA), _a_credito(local, marta))

    assert respuesta.status_code == 422
    assert "no tiene cupo" in respuesta.json()["detail"]


def test_superar_el_cupo_exige_al_administrador(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero
) -> None:
    _vender(cliente, encabezados(*CAJERA), _a_credito(local, marta))  # debe 400.000

    vendedora = _vender(cliente, encabezados(*CAJERA), _a_credito(local, marta, 1))
    administradora = _vender(cliente, encabezados(*ADMIN), _a_credito(local, marta, 1))

    assert vendedora.status_code == 422
    assert "le quedan 100000" in vendedora.json()["detail"]
    assert administradora.status_code == 201


# --- Abonos ---------------------------------------------------------------------------


def test_el_abono_se_aplica_desde_la_deuda_mas_antigua(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero, sesion: Session
) -> None:
    cabecera = encabezados(*ADMIN)
    primera = _vender(cliente, cabecera, _a_credito(local, marta, 1)).json()
    segunda = _vender(cliente, cabecera, _a_credito(local, marta, 1)).json()

    recibo = _abonar(cliente, cabecera, marta, "250000").json()

    assert recibo["numero"] == "RC-000001"
    assert [(a["venta_numero"], a["valor"]) for a in recibo["aplicado_a"]] == [
        (primera["numero"], "200000.00"),
        (segunda["numero"], "50000.00"),
    ]
    assert recibo["deuda_restante"] == "150000.00"
    estados = {c.saldo: c.estado for c in sesion.scalars(select(CuentaPorCobrar))}
    assert estados == {Decimal(0): EstadoCuenta.PAGADA, Decimal(150000): EstadoCuenta.PENDIENTE}


def test_no_se_acepta_abonar_mas_de_lo_que_debe(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero
) -> None:
    cabecera = encabezados(*CAJERA)
    _vender(cliente, cabecera, _a_credito(local, marta, 1))

    assert _abonar(cliente, cabecera, marta, "200000.01").status_code == 422


def test_un_reintento_no_cobra_dos_veces(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero
) -> None:
    cabecera = encabezados(*CAJERA)
    _vender(cliente, cabecera, _a_credito(local, marta))
    clave = str(uuid.uuid4())

    primero = _abonar(cliente, cabecera, marta, "100000", clave)
    reintento = _abonar(cliente, cabecera, marta, "100000", clave)

    assert (primero.status_code, reintento.status_code) == (201, 200)
    assert reintento.json()["deuda_restante"] == "300000.00"


def test_la_cartera_muestra_el_total_por_cliente(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero
) -> None:
    cabecera = encabezados(*CAJERA)
    _vender(cliente, cabecera, _a_credito(local, marta, 1))
    _vender(cliente, cabecera, _a_credito(local, marta, 1))

    deudores = cliente.get("/api/cartera/deudores", headers=cabecera).json()
    resumen = cliente.get("/api/cartera/resumen", headers=cabecera).json()

    assert [(d["nombre"], d["deuda"]) for d in deudores["elementos"]] == [
        ("Marta Gómez", "400000.00")
    ]
    assert resumen["clientes_con_deuda"] == 1


# --- Devoluciones y cambios ------------------------------------------------------------


def test_devolucion_vuelve_al_lote_mas_reciente_con_su_costo(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero, sesion: Session
) -> None:
    cabecera = encabezados(*ADMIN)
    # 3 edredones: 2 del lote de 100.000 y 1 del de 120.000
    venta = _vender(
        cliente, cabecera, _venta(local, (local.edredon, 3, 0), cliente_id=str(marta.id))
    ).json()

    devolucion = _devolver(cliente, cabecera, venta, local, 1, "SALDO_A_FAVOR").json()

    assert devolucion["valor"] == "200000.00"
    lotes = {lote.costo_unitario: lote.cantidad_disponible for lote in sesion.scalars(select(Lote))}
    assert lotes[Decimal(120000)] == 5
    assert _disponible(sesion, local.edredon) == 5
    ficha = cliente.get(f"/api/clientes/{marta.id}", headers=cabecera).json()
    # Quedó vendido: 2 edredones de 200.000 que costaron 100.000 cada uno
    assert ficha["compras"]["total_comprado"] == "400000.00"
    assert ficha["compras"]["ganancia"] == "200000.00"


def test_el_cambio_usa_el_saldo_a_favor(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero
) -> None:
    cabecera = encabezados(*CAJERA)
    venta = _vender(
        cliente, cabecera, _venta(local, (local.edredon, 1, 0), cliente_id=str(marta.id))
    ).json()
    _devolver(cliente, cabecera, venta, local, 1, "SALDO_A_FAVOR")

    cambio = _vender(
        cliente,
        cabecera,
        _venta(
            local,
            (local.sabana, 2, 0),
            cliente_id=str(marta.id),
            medio_pago=None,
            saldo_aplicado="160000",
        ),
    )

    assert cambio.status_code == 201
    assert _saldo_a_favor(cliente, cabecera, marta) == "40000.00"


def test_devolucion_a_credito_rebaja_primero_la_deuda(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero, sesion: Session
) -> None:
    cabecera = encabezados(*CAJERA)
    venta = _vender(cliente, cabecera, _a_credito(local, marta)).json()  # 400.000
    _abonar(cliente, cabecera, marta, "300000")  # debe 100.000

    devolucion = _devolver(cliente, cabecera, venta, local, 1, "REEMBOLSO").json()

    assert devolucion["aplicado_a_deuda"] == "100000.00"
    assert devolucion["reintegro"] == "100000.00"
    assert sesion.scalars(select(CuentaPorCobrar)).one().estado == EstadoCuenta.PAGADA
    assert _saldo_a_favor(cliente, cabecera, marta) == "0.00"


def test_no_se_devuelve_mas_de_lo_vendido(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero
) -> None:
    cabecera = encabezados(*CAJERA)
    venta = _vender(
        cliente, cabecera, _venta(local, (local.edredon, 2, 0), cliente_id=str(marta.id))
    ).json()
    _devolver(cliente, cabecera, venta, local, 1, "REEMBOLSO")

    respuesta = _devolver(cliente, cabecera, venta, local, 2, "REEMBOLSO")

    assert respuesta.status_code == 422
    assert "máximo 1" in respuesta.json()["detail"]


def test_anular_devuelve_todo_y_cierra_la_venta(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero, sesion: Session
) -> None:
    cabecera = encabezados(*CAJERA)
    venta = _vender(cliente, cabecera, _a_credito(local, marta, 2)).json()
    anular = {"motivo": "Se registró al cliente equivocado"}

    primera = cliente.post(f"/api/ventas/{venta['id']}/anular", json=anular, headers=cabecera)
    segunda = cliente.post(f"/api/ventas/{venta['id']}/anular", json=anular, headers=cabecera)

    assert primera.status_code == 200
    assert segunda.status_code == 422
    assert _disponible(sesion, local.edredon) == 7
    assert sesion.scalars(select(CuentaPorCobrar)).one().estado == EstadoCuenta.ANULADA
    detalle = cliente.get(f"/api/ventas/{venta['id']}", headers=cabecera).json()
    assert detalle["estado"] == "ANULADA"


def test_devolver_exige_permiso(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero
) -> None:
    venta = _vender(cliente, encabezados(*CAJERA), _venta(local, (local.edredon, 1, 0))).json()

    respuesta = _devolver(cliente, encabezados(*VENDEDOR), venta, local, 1, "REEMBOLSO")

    assert respuesta.status_code == 403


# --- Eliminar y restaurar abonos -------------------------------------------------------

TESORERA = (*CAJERA, "cartera.eliminar_abono")


def test_eliminar_un_abono_devuelve_la_deuda_y_se_puede_restaurar(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero
) -> None:
    cabecera = encabezados(*TESORERA)
    _vender(cliente, cabecera, _a_credito(local, marta))
    recibo = _abonar(cliente, cabecera, marta, "150000").json()
    motivo = {"motivo": "Se registró a la clienta equivocada"}

    eliminado = cliente.post(
        f"/api/cartera/recibos/{recibo['id']}/eliminar", json=motivo, headers=cabecera
    ).json()
    vigentes = cliente.get("/api/cartera/recibos", headers=cabecera).json()
    todos = cliente.get("/api/cartera/recibos?incluir_eliminados=true", headers=cabecera).json()
    restaurado = cliente.post(
        f"/api/cartera/recibos/{recibo['id']}/restaurar", headers=cabecera
    ).json()

    assert eliminado["deuda_restante"] == "400000.00"
    assert (vigentes["total"], todos["total"]) == (0, 1)
    assert todos["elementos"][0]["motivo_eliminacion"] == motivo["motivo"]
    assert restaurado["deuda_restante"] == "250000.00"
    assert restaurado["eliminado_en"] is None


def test_no_se_restaura_si_la_deuda_ya_se_pago_con_otro_abono(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero
) -> None:
    cabecera = encabezados(*TESORERA)
    _vender(cliente, cabecera, _a_credito(local, marta))
    recibo = _abonar(cliente, cabecera, marta, "150000").json()
    cliente.post(
        f"/api/cartera/recibos/{recibo['id']}/eliminar",
        json={"motivo": "Se registró dos veces"},
        headers=cabecera,
    )
    _abonar(cliente, cabecera, marta, "400000")  # pagó todo

    respuesta = cliente.post(f"/api/cartera/recibos/{recibo['id']}/restaurar", headers=cabecera)

    assert respuesta.status_code == 422


def test_eliminar_abonos_exige_su_permiso(
    cliente: TestClient, encabezados: Encabezados, local: Local, marta: Tercero
) -> None:
    cabecera = encabezados(*CAJERA)
    _vender(cliente, cabecera, _a_credito(local, marta))
    recibo = _abonar(cliente, cabecera, marta, "100000").json()

    respuesta = cliente.post(
        f"/api/cartera/recibos/{recibo['id']}/eliminar",
        json={"motivo": "Prueba de permiso"},
        headers=cabecera,
    )

    assert respuesta.status_code == 403
