import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from everest_api.modulos.catalogo.modelos import Categoria, Producto, Variante
from everest_api.modulos.inventario.modelos import Lote
from everest_api.modulos.nucleo.modelos import Secuencia, Sede
from everest_api.modulos.terceros.modelos import Tercero
from everest_api.modulos.ventas.modelos import Venta
from tests.conftest import Encabezados

VENDEDOR = ("ventas.crear", "ventas.ver", "inventario.ver", "terceros.ver")
DUENA = (*VENDEDOR, "costos.ver", "ventas.descuento_sin_tope")


@dataclass
class Local:
    sede: Sede
    cliente: Tercero
    edredon: Variante
    sabana: Variante


@pytest.fixture
def local(sesion: Session) -> Local:
    sede = Sede(nombre="Chiscas", ciudad="Chiscas")
    categoria = Categoria(nombre="Hogar", prefijo="HOG")
    edredon = Variante(
        producto=Producto(codigo="EDR-001", nombre="Edredón", categoria=categoria),
        sku="EDR-001-01",
        atributos={"tamano": "Doble"},
        precio_venta=Decimal(200000),
    )
    sabana = Variante(
        producto=Producto(
            codigo="SAB-001", nombre="Sábana", categoria=categoria, iva_pct=Decimal(19)
        ),
        sku="SAB-001-01",
        precio_venta=Decimal(80000),
    )
    ana = Tercero(
        nombre="Ana Rodríguez", es_cliente=True, celular="3001112233", municipio_codigo="15180"
    )
    sesion.add_all([sede, ana, edredon, sabana, Secuencia(codigo="VENTA", prefijo="VTA")])
    sesion.flush()

    hace_un_mes = datetime.now(UTC) - timedelta(days=30)
    for variante, dias, cantidad, costo in [
        (edredon, 0, 2, 100000),
        (edredon, 10, 5, 120000),
        (sabana, 0, 10, 40000),
    ]:
        sesion.add(
            Lote(
                variante_id=variante.id,
                sede_id=sede.id,
                fecha_entrada=hace_un_mes + timedelta(days=dias),
                costo_unitario=Decimal(costo),
                cantidad_inicial=cantidad,
                cantidad_disponible=cantidad,
                origen_tipo="PRUEBA",
            )
        )
    sesion.flush()
    return Local(sede, ana, edredon, sabana)


def _venta(local: Local, *items: tuple[Variante, int, int], **extra: Any) -> dict[str, Any]:
    return {
        "sede_id": str(local.sede.id),
        "cliente_id": str(local.cliente.id),
        "medio_pago": "NEQUI",
        "items": [
            {"variante_id": str(v.id), "cantidad": cantidad, "descuento_pct": str(descuento)}
            for v, cantidad, descuento in items
        ],
    } | extra


def _vender(
    cliente: TestClient, cabecera: dict[str, str], datos: dict[str, Any], clave: str | None = None
) -> Any:
    clave = clave or str(uuid.uuid4())
    return cliente.post("/api/ventas", json=datos, headers=cabecera | {"Idempotency-Key": clave})


def _disponible(sesion: Session, variante: Variante) -> int:
    return (
        sesion.scalar(
            select(func.sum(Lote.cantidad_disponible)).where(Lote.variante_id == variante.id)
        )
        or 0
    )


def test_venta_de_contado_sale_por_peps(
    cliente: TestClient, encabezados: Encabezados, local: Local, sesion: Session
) -> None:
    respuesta = _vender(cliente, encabezados(*DUENA), _venta(local, (local.edredon, 3, 0)))

    venta = respuesta.json()
    assert respuesta.status_code == 201
    assert venta["numero"] == "VTA-000001"
    assert venta["cliente_nombre"] == "Ana Rodríguez"
    assert venta["total"] == "600000.00"
    # 2 del lote viejo a 100.000 y 1 del nuevo a 120.000
    assert venta["costo_total"] == "320000.00"
    assert venta["ganancia"] == "280000.00"
    assert venta["items"][0]["descripcion"] == "Edredón Doble"
    assert _disponible(sesion, local.edredon) == 4


def test_un_reintento_no_duplica_la_venta(
    cliente: TestClient, encabezados: Encabezados, local: Local, sesion: Session
) -> None:
    cabecera = encabezados(*VENDEDOR)
    datos = _venta(local, (local.edredon, 1, 0))
    clave = str(uuid.uuid4())

    primera = _vender(cliente, cabecera, datos, clave)
    reintento = _vender(cliente, cabecera, datos, clave)

    assert (primera.status_code, reintento.status_code) == (201, 200)
    assert primera.json()["id"] == reintento.json()["id"]
    assert sesion.scalar(select(func.count()).select_from(Venta)) == 1
    assert _disponible(sesion, local.edredon) == 6


def test_sin_stock_suficiente_no_se_vende_nada(
    cliente: TestClient, encabezados: Encabezados, local: Local, sesion: Session
) -> None:
    datos = _venta(local, (local.sabana, 1, 0), (local.edredon, 8, 0))

    respuesta = _vender(cliente, encabezados(*VENDEDOR), datos)

    assert respuesta.status_code == 422
    assert "pediste 8 y hay 7" in respuesta.json()["detail"]
    assert _disponible(sesion, local.sabana) == 10


@pytest.mark.parametrize(
    ("descuento", "global_pct", "permisos", "estado"),
    [
        (20, 0, VENDEDOR, 201),
        (25, 0, VENDEDOR, 422),
        (15, 10, VENDEDOR, 422),  # 15 % y luego 10 % es un 23,5 %
        (40, 0, DUENA, 201),
    ],
    ids=["en el tope", "sobre el tope", "encadenado sobre el tope", "con autorización"],
)
def test_tope_de_descuento(
    cliente: TestClient,
    encabezados: Encabezados,
    local: Local,
    descuento: int,
    global_pct: int,
    permisos: tuple[str, ...],
    estado: int,
) -> None:
    datos = _venta(local, (local.edredon, 1, descuento), descuento_global_pct=str(global_pct))

    assert _vender(cliente, encabezados(*permisos), datos).status_code == estado


def test_el_iva_va_incluido_en_el_precio(
    cliente: TestClient, encabezados: Encabezados, local: Local
) -> None:
    venta = _vender(cliente, encabezados(*VENDEDOR), _venta(local, (local.sabana, 1, 0))).json()

    assert venta["total"] == "80000.00"
    assert venta["iva"] == "12773.11"


def test_el_vendedor_no_ve_costos(
    cliente: TestClient, encabezados: Encabezados, local: Local
) -> None:
    venta = _vender(cliente, encabezados(*VENDEDOR), _venta(local, (local.edredon, 1, 0))).json()

    assert venta["costo_total"] is None
    assert venta["items"][0]["costo_total"] is None


def test_la_venta_alimenta_la_ficha_del_cliente(
    cliente: TestClient, encabezados: Encabezados, local: Local, sesion: Session
) -> None:
    marta = Tercero(nombre="Marta Gómez", es_cliente=True, numero_documento="1052345678")
    sesion.add(marta)
    sesion.flush()
    cabecera = encabezados(*DUENA)

    _vender(cliente, cabecera, _venta(local, (local.edredon, 3, 0), cliente_id=str(marta.id)))
    ficha = cliente.get(f"/api/clientes/{marta.id}", headers=cabecera).json()

    assert ficha["compras"]["total_comprado"] == "600000.00"
    assert ficha["compras"]["ganancia"] == "280000.00"


def test_exige_clave_de_idempotencia(
    cliente: TestClient, encabezados: Encabezados, local: Local
) -> None:
    respuesta = cliente.post(
        "/api/ventas",
        json=_venta(local, (local.edredon, 1, 0)),
        headers=encabezados(*VENDEDOR),
    )

    assert respuesta.status_code == 422


def test_descuento_en_pesos(cliente: TestClient, encabezados: Encabezados, local: Local) -> None:
    datos = _venta(local, (local.edredon, 2, 0))
    datos["items"][0] = datos["items"][0] | {"descuento_pct": "0", "descuento_valor": "30000"}

    venta = _vender(cliente, encabezados(*VENDEDOR), datos).json()

    assert venta["total"] == "370000.00"
    assert venta["descuento"] == "30000.00"


def test_el_pago_se_puede_dividir_entre_dos_medios(
    cliente: TestClient, encabezados: Encabezados, local: Local
) -> None:
    pagos = [
        {"medio_pago": "EFECTIVO", "valor": "100000"},
        {"medio_pago": "NEQUI", "valor": "100000"},
    ]
    datos = _venta(local, (local.edredon, 1, 0), medio_pago=None, pagos=pagos)
    cabecera = encabezados(*VENDEDOR)

    venta = _vender(cliente, cabecera, datos).json()
    con_nequi = cliente.get("/api/ventas?medio_pago=NEQUI", headers=cabecera).json()

    assert {p["medio_pago"] for p in venta["pagos"]} == {"EFECTIVO", "NEQUI"}
    assert con_nequi["total"] == 1
    assert set(con_nequi["elementos"][0]["medios_pago"]) == {"EFECTIVO", "NEQUI"}


def test_los_pagos_deben_sumar_el_total(
    cliente: TestClient, encabezados: Encabezados, local: Local
) -> None:
    pagos = [{"medio_pago": "EFECTIVO", "valor": "100000"}]
    datos = _venta(local, (local.edredon, 1, 0), medio_pago=None, pagos=pagos)

    respuesta = _vender(cliente, encabezados(*VENDEDOR), datos)

    assert respuesta.status_code == 422
    assert "deben coincidir" in respuesta.json()["detail"]
