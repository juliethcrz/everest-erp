import uuid
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from everest_api.modulos.catalogo.modelos import Categoria, Producto, Variante
from everest_api.modulos.compras.esquemas import ItemCompraCrear
from everest_api.modulos.compras.modelos import Compra
from everest_api.modulos.compras.servicio import costos_con_transporte
from everest_api.modulos.inventario.modelos import Lote
from everest_api.modulos.nucleo.modelos import Secuencia, Sede
from everest_api.modulos.terceros.modelos import Tercero, TipoDocumento
from tests.conftest import Encabezados

COMPRADOR = ("compras.registrar", "compras.anular", "inventario.ver")


@dataclass
class Escenario:
    sede: Sede
    proveedor: Tercero
    sabana: Variante
    edredon: Variante


@pytest.fixture
def escenario(sesion: Session) -> Escenario:
    sede = Sede(nombre="Chiscas", ciudad="Chiscas")
    proveedor = Tercero(
        nombre="Samytex",
        es_proveedor=True,
        tipo_documento=TipoDocumento.NIT,
        numero_documento="900123456-1",
    )
    categoria = Categoria(nombre="Hogar", prefijo="HOG")
    sabana = Variante(
        producto=Producto(codigo="SAB-001", nombre="Sábana", categoria=categoria),
        sku="SAB-001-01",
        precio_venta=Decimal(60000),
    )
    edredon = Variante(
        producto=Producto(codigo="EDR-001", nombre="Edredón", categoria=categoria),
        sku="EDR-001-01",
        precio_venta=Decimal(120000),
    )
    sesion.add_all([sede, proveedor, sabana, edredon, Secuencia(codigo="COMPRA", prefijo="CMP")])
    sesion.add(Secuencia(codigo="DEVOLUCION_COMPRA", prefijo="DVC"))
    sesion.flush()
    return Escenario(sede, proveedor, sabana, edredon)


def _compra(e: Escenario, **extra: Any) -> dict[str, Any]:
    return {
        "proveedor_id": str(e.proveedor.id),
        "sede_id": str(e.sede.id),
        "forma_pago": "CREDITO",
        "transporte": "40000",
        "items": [
            {"variante_id": str(e.sabana.id), "cantidad": 10, "costo_unitario": "20000"},
            {"variante_id": str(e.edredon.id), "cantidad": 5, "costo_unitario": "40000"},
        ],
    } | extra


def _registrar(cliente: TestClient, cabecera: dict[str, str], e: Escenario, **extra: Any) -> Any:
    return cliente.post("/api/compras", json=_compra(e, **extra), headers=cabecera)


def test_el_transporte_se_reparte_segun_el_valor_de_cada_item() -> None:
    items = [
        ItemCompraCrear(variante_id=uuid.uuid4(), cantidad=10, costo_unitario=Decimal(20000)),
        ItemCompraCrear(variante_id=uuid.uuid4(), cantidad=5, costo_unitario=Decimal(40000)),
    ]

    # Cada ítem vale 200.000, así que cada uno absorbe la mitad de los 40.000 de flete
    finales = costos_con_transporte(items, Decimal(40000))

    assert finales == [Decimal("22000.00"), Decimal("44000.00")]


def test_registrar_compra_crea_lotes_y_kardex(
    cliente: TestClient, encabezados: Encabezados, escenario: Escenario
) -> None:
    cabecera = encabezados(*COMPRADOR)

    compra = _registrar(cliente, cabecera, escenario).json()

    assert compra["numero"] == "CMP-000001"
    assert compra["total"] == "440000.00"
    assert [i["costo_unitario_final"] for i in compra["items"]] == ["22000.00", "44000.00"]
    kardex = cliente.get(
        f"/api/inventario/kardex/{escenario.sabana.id}?sede_id={escenario.sede.id}",
        headers=cabecera,
    ).json()
    assert kardex["saldo_actual"] == 10
    assert kardex["movimientos"][0]["tipo"] == "ENTRADA_COMPRA"


def test_los_consecutivos_no_se_repiten(
    cliente: TestClient, encabezados: Encabezados, escenario: Escenario
) -> None:
    cabecera = encabezados(*COMPRADOR)

    numeros = [_registrar(cliente, cabecera, escenario).json()["numero"] for _ in range(2)]

    assert numeros == ["CMP-000001", "CMP-000002"]


@pytest.mark.parametrize(
    "cambio",
    [
        {"fecha": "2099-01-01T00:00:00-05:00"},
        {"transporte": "-1"},
        {"items": []},
    ],
    ids=["fecha futura", "transporte negativo", "sin items"],
)
def test_rechaza_compras_mal_formadas(
    cliente: TestClient, encabezados: Encabezados, escenario: Escenario, cambio: dict[str, Any]
) -> None:
    respuesta = _registrar(cliente, encabezados(*COMPRADOR), escenario, **cambio)

    assert respuesta.status_code == 422


def test_no_admite_la_misma_variante_dos_veces(
    cliente: TestClient, encabezados: Encabezados, escenario: Escenario
) -> None:
    item = {"variante_id": str(escenario.sabana.id), "cantidad": 1, "costo_unitario": "1000"}

    respuesta = _registrar(cliente, encabezados(*COMPRADOR), escenario, items=[item, item])

    assert respuesta.status_code == 422


def test_solo_se_compra_a_proveedores(
    cliente: TestClient, encabezados: Encabezados, escenario: Escenario, sesion: Session
) -> None:
    persona = Tercero(nombre="Doña Rosa", es_cliente=True)
    sesion.add(persona)
    sesion.flush()

    respuesta = _registrar(
        cliente, encabezados(*COMPRADOR), escenario, proveedor_id=str(persona.id)
    )

    assert respuesta.status_code == 422


def test_anular_retira_la_mercancia_del_inventario(
    cliente: TestClient, encabezados: Encabezados, escenario: Escenario
) -> None:
    cabecera = encabezados(*COMPRADOR)
    compra_id = _registrar(cliente, cabecera, escenario).json()["id"]

    anulada = cliente.post(
        f"/api/compras/{compra_id}/anular", json={"motivo": "Llegó defectuosa"}, headers=cabecera
    )
    otra_vez = cliente.post(
        f"/api/compras/{compra_id}/anular", json={"motivo": "Llegó defectuosa"}, headers=cabecera
    )

    assert anulada.json()["estado"] == "ANULADA"
    assert otra_vez.status_code == 422
    kardex = cliente.get(
        f"/api/inventario/kardex/{escenario.sabana.id}?sede_id={escenario.sede.id}",
        headers=cabecera,
    ).json()
    assert kardex["saldo_actual"] == 0
    assert kardex["movimientos"][-1]["tipo"] == "SALIDA_ANULACION_COMPRA"


def test_no_se_anula_si_ya_se_vendio_parte(
    cliente: TestClient, encabezados: Encabezados, escenario: Escenario, sesion: Session
) -> None:
    cabecera = encabezados(*COMPRADOR)
    compra_id = _registrar(cliente, cabecera, escenario).json()["id"]
    lote = sesion.scalars(select(Lote).where(Lote.variante_id == escenario.sabana.id)).one()
    lote.cantidad_disponible -= 1  # simula una venta
    sesion.flush()

    respuesta = cliente.post(
        f"/api/compras/{compra_id}/anular", json={"motivo": "Llegó defectuosa"}, headers=cabecera
    )

    assert respuesta.status_code == 422


def test_anular_exige_su_propio_permiso(
    cliente: TestClient, encabezados: Encabezados, escenario: Escenario
) -> None:
    compra_id = _registrar(cliente, encabezados(*COMPRADOR), escenario).json()["id"]

    respuesta = cliente.post(
        f"/api/compras/{compra_id}/anular",
        json={"motivo": "Llegó defectuosa"},
        headers=encabezados("compras.registrar"),
    )

    assert respuesta.status_code == 403


def _devolver(
    cliente: TestClient, cabecera: dict[str, str], compra_id: str, variante: Variante, **extra: Any
) -> Any:
    datos = {
        "motivo": "Llegaron en otro color",
        "items": [{"variante_id": str(variante.id), "cantidad": 3}],
    } | extra
    return cliente.post(f"/api/compras/{compra_id}/devoluciones", json=datos, headers=cabecera)


def _saldo(cliente: TestClient, cabecera: dict[str, str], e: Escenario) -> str:
    respuesta = cliente.get(f"/api/proveedores/{e.proveedor.id}/saldo", headers=cabecera)
    return respuesta.json()["saldo"]  # type: ignore[no-any-return]


def test_devolucion_parcial_genera_saldo_sin_el_flete(
    cliente: TestClient, encabezados: Encabezados, escenario: Escenario
) -> None:
    cabecera = encabezados(*COMPRADOR)
    compra_id = _registrar(cliente, cabecera, escenario, forma_pago="CONTADO").json()["id"]

    devolucion = _devolver(cliente, cabecera, compra_id, escenario.sabana).json()

    # 3 sábanas pagadas a 20.000 que con el flete costaban 22.000 cada una
    assert devolucion["numero"] == "DVC-000001"
    assert devolucion["valor"] == "60000.00"
    assert devolucion["flete_perdido"] == "6000.00"
    assert _saldo(cliente, cabecera, escenario) == "60000.00"
    kardex = cliente.get(
        f"/api/inventario/kardex/{escenario.sabana.id}?sede_id={escenario.sede.id}",
        headers=cabecera,
    ).json()
    assert kardex["saldo_actual"] == 7
    assert kardex["movimientos"][-1]["tipo"] == "SALIDA_DEVOLUCION_PROVEEDOR"


def test_solo_se_devuelve_lo_que_sigue_en_bodega(
    cliente: TestClient, encabezados: Encabezados, escenario: Escenario, sesion: Session
) -> None:
    cabecera = encabezados(*COMPRADOR)
    compra_id = _registrar(cliente, cabecera, escenario).json()["id"]
    lote = sesion.scalars(select(Lote).where(Lote.variante_id == escenario.sabana.id)).one()
    lote.cantidad_disponible = 2  # se vendieron 8
    sesion.flush()

    respuesta = _devolver(cliente, cabecera, compra_id, escenario.sabana)

    assert respuesta.status_code == 422
    assert "quedan 2 unidades" in respuesta.json()["detail"]


def test_no_se_devuelve_lo_que_no_vino_en_la_compra(
    cliente: TestClient, encabezados: Encabezados, escenario: Escenario
) -> None:
    cabecera = encabezados(*COMPRADOR)
    compra = _compra(escenario)
    compra["items"] = compra["items"][:1]
    compra_id = cliente.post("/api/compras", json=compra, headers=cabecera).json()["id"]

    respuesta = _devolver(cliente, cabecera, compra_id, escenario.edredon)

    assert respuesta.status_code == 422


def test_un_reembolso_no_deja_saldo_a_favor(
    cliente: TestClient, encabezados: Encabezados, escenario: Escenario
) -> None:
    cabecera = encabezados(*COMPRADOR)
    compra_id = _registrar(cliente, cabecera, escenario).json()["id"]

    _devolver(cliente, cabecera, compra_id, escenario.sabana, forma_reintegro="REEMBOLSO")

    assert _saldo(cliente, cabecera, escenario) == "0.00"


def test_el_saldo_a_favor_se_usa_en_la_siguiente_compra(
    cliente: TestClient, encabezados: Encabezados, escenario: Escenario
) -> None:
    cabecera = encabezados(*COMPRADOR)
    compra_id = _registrar(cliente, cabecera, escenario, forma_pago="CONTADO").json()["id"]
    _devolver(cliente, cabecera, compra_id, escenario.sabana)

    exceso = _registrar(cliente, cabecera, escenario, saldo_aplicado="60000.01")
    nueva = _registrar(cliente, cabecera, escenario, saldo_aplicado="50000").json()

    assert exceso.status_code == 422
    assert nueva["por_pagar"] == "390000.00"
    assert _saldo(cliente, cabecera, escenario) == "10000.00"


def test_anular_una_compra_devuelve_el_saldo_que_uso(
    cliente: TestClient, encabezados: Encabezados, escenario: Escenario
) -> None:
    cabecera = encabezados(*COMPRADOR)
    primera = _registrar(cliente, cabecera, escenario, forma_pago="CONTADO").json()["id"]
    _devolver(cliente, cabecera, primera, escenario.sabana)
    segunda = _registrar(cliente, cabecera, escenario, saldo_aplicado="60000").json()["id"]

    cliente.post(
        f"/api/compras/{segunda}/anular", json={"motivo": "Pedido duplicado"}, headers=cabecera
    )

    assert _saldo(cliente, cabecera, escenario) == "60000.00"


def test_no_se_devuelve_mercancia_de_una_compra_anulada(
    cliente: TestClient, encabezados: Encabezados, escenario: Escenario
) -> None:
    cabecera = encabezados(*COMPRADOR)
    compra_id = _registrar(cliente, cabecera, escenario).json()["id"]
    cliente.post(
        f"/api/compras/{compra_id}/anular", json={"motivo": "Pedido duplicado"}, headers=cabecera
    )

    assert _devolver(cliente, cabecera, compra_id, escenario.sabana).status_code == 422


def test_la_lista_trae_el_proveedor_y_el_detalle_el_nombre_de_cada_producto(
    cliente: TestClient, encabezados: Encabezados, escenario: Escenario
) -> None:
    cabecera = encabezados(*COMPRADOR)
    compra = _registrar(cliente, cabecera, escenario).json()

    pagina = cliente.get("/api/compras", headers=cabecera).json()
    detalle = cliente.get(f"/api/compras/{compra['id']}", headers=cabecera).json()

    assert pagina["elementos"][0]["proveedor_nombre"] == escenario.proveedor.nombre
    assert [i["descripcion"] for i in detalle["items"]] == ["Sábana", "Edredón"]


def test_ultimo_costo_por_proveedor(
    cliente: TestClient, encabezados: Encabezados, escenario: Escenario, sesion: Session
) -> None:
    cabecera = encabezados(*COMPRADOR)
    primera = _registrar(cliente, cabecera, escenario).json()
    # La primera compra queda diez días atrás, para que haya una más reciente
    compra = sesion.get(Compra, uuid.UUID(primera["id"]))
    assert compra is not None
    compra.fecha = compra.fecha - timedelta(days=10)
    sesion.flush()
    items = [{"variante_id": str(escenario.sabana.id), "cantidad": 4, "costo_unitario": "21500"}]
    _registrar(cliente, cabecera, escenario, items=items, transporte="0")

    def costos(proveedor: uuid.UUID) -> dict[str, str]:
        respuesta = cliente.get(
            "/api/compras/ultimos-costos",
            params={
                "proveedor_id": str(proveedor),
                "variante_id": [str(escenario.sabana.id), str(escenario.edredon.id)],
            },
            headers=cabecera,
        )
        assert respuesta.status_code == 200, respuesta.text
        return {c["variante_id"]: c["costo_unitario"] for c in respuesta.json()}

    # La sábana toma el de la compra más reciente; el edredón, el único que hay. Sin flete.
    assert costos(escenario.proveedor.id) == {
        str(escenario.sabana.id): "21500.00",
        str(escenario.edredon.id): "40000.00",
    }
    assert costos(uuid.uuid4()) == {}


def test_resumen_por_proveedor(
    cliente: TestClient, encabezados: Encabezados, escenario: Escenario
) -> None:
    cabecera = encabezados(*COMPRADOR)
    _registrar(cliente, cabecera, escenario)

    resumen = cliente.get("/api/compras/por-proveedor", headers=cabecera).json()

    fila = next(p for p in resumen if p["proveedor_id"] == str(escenario.proveedor.id))
    assert (fila["comprado_12_meses"], fila["numero_compras"]) == ("440000.00", 1)
    assert fila["flete_pct"] == "10.0"  # $40.000 de flete sobre $400.000 de mercancía
    assert fila["por_pagar"] == "440000.00"  # a crédito: se debe todo
    assert fila["ultima_compra"] is not None
