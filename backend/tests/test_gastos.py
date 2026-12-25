from datetime import datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from everest_api.modulos.finanzas.resultado import Periodo, punto_de_equilibrio
from everest_api.modulos.gastos.modelos import CategoriaGasto, GrupoGasto
from everest_api.modulos.nucleo.modelos import Secuencia
from tests.conftest import Encabezados
from tests.test_clientes import Tienda
from tests.test_clientes import tienda as tienda  # noqa: F401  (fixture)

HOY = datetime.now(ZoneInfo("America/Bogota")).date()
MES = HOY.strftime("%Y-%m")
CONTADORA = ("gastos.ver", "gastos.registrar")


@pytest.fixture
def categorias(sesion: Session, tienda: Tienda) -> dict[str, CategoriaGasto]:
    nombres = {
        "Sueldos": GrupoGasto.ADMINISTRATIVO,
        "Arriendo del local": GrupoGasto.ADMINISTRATIVO,
        "Transporte y domicilios": GrupoGasto.OPERATIVO,
    }
    creadas = {n: CategoriaGasto(nombre=n, grupo=g) for n, g in nombres.items()}
    sesion.add_all([*creadas.values(), Secuencia(codigo="GASTO", prefijo="GTO")])
    sesion.flush()
    return creadas


def _gasto(
    cliente: TestClient,
    cabecera: dict[str, str],
    tienda: Tienda,
    categoria: CategoriaGasto,
    valor: str,
    **extra: Any,
) -> Any:
    datos = {
        "fecha": HOY.isoformat(),
        "categoria_id": str(categoria.id),
        "sede_id": str(tienda.sede.id),
        "descripcion": "Gasto de prueba",
        "medio_pago": "EFECTIVO",
        "valor": valor,
    } | extra
    return cliente.post("/api/gastos", json=datos, headers=cabecera)


def _resumen(cliente: TestClient, cabecera: dict[str, str]) -> Any:
    return cliente.get(f"/api/gastos/resumen?mes={MES}", headers=cabecera).json()


def test_registrar_y_anular_un_gasto(
    cliente: TestClient, encabezados: Encabezados, tienda: Tienda, categorias: dict[str, Any]
) -> None:
    cabecera = encabezados(*CONTADORA)
    gasto = _gasto(cliente, cabecera, tienda, categorias["Sueldos"], "900000").json()
    _gasto(cliente, cabecera, tienda, categorias["Transporte y domicilios"], "38000")

    anulado = cliente.post(
        f"/api/gastos/{gasto['id']}/anular",
        json={"motivo": "Se registró dos veces"},
        headers=cabecera,
    ).json()
    listado = cliente.get(f"/api/gastos?mes={MES}", headers=cabecera).json()

    assert gasto["numero"] == "GTO-000001"
    assert anulado["estado"] == "ANULADO"
    # Un gasto anulado no se borra: sigue en la lista, pero ya no resta
    assert listado["total"] == 2
    assert _resumen(cliente, cabecera)["total"] == "38000.00"


def test_no_acepta_gastos_con_fecha_futura(
    cliente: TestClient, encabezados: Encabezados, tienda: Tienda, categorias: dict[str, Any]
) -> None:
    respuesta = _gasto(
        cliente,
        encabezados(*CONTADORA),
        tienda,
        categorias["Sueldos"],
        "900000",
        fecha="2099-01-01",
    )

    assert respuesta.status_code == 422


def test_de_la_venta_al_bolsillo(
    cliente: TestClient, encabezados: Encabezados, tienda: Tienda, categorias: dict[str, Any]
) -> None:
    marta = tienda.cliente()
    tienda.vender(marta, 0, 600000, 336000)
    tienda.vender(marta, 0, 400000, 224000, credito=True)
    cabecera = encabezados(*CONTADORA)
    _gasto(cliente, cabecera, tienda, categorias["Arriendo del local"], "200000")

    cascada = _resumen(cliente, cabecera)["cascada"]

    assert cascada["ventas"] == "1000000.00"
    assert cascada["costo_mercancia"] == "560000.00"
    assert cascada["ganancia_bruta"] == "440000.00"
    assert cascada["margen_bruto_pct"] == "44.0"
    assert cascada["utilidad"] == "240000.00"
    assert cascada["margen_neto_pct"] == "24.0"


def test_los_gastos_fijos_avisan_si_falta_registrarlos(
    cliente: TestClient, encabezados: Encabezados, tienda: Tienda, categorias: dict[str, Any]
) -> None:
    cabecera = encabezados(*CONTADORA)
    marta = tienda.cliente()
    tienda.vender(marta, 0, 1000000, 560000)
    arriendo = cliente.post(
        "/api/gastos/fijos",
        json={
            "descripcion": "Arriendo del local",
            "categoria_id": str(categorias["Arriendo del local"].id),
            "beneficiario": "Sra. Mercedes",
            "valor": "450000",
            "dia_del_mes": 1,
            "medio_pago": "EFECTIVO",
        },
        headers=cabecera,
    ).json()

    antes = _resumen(cliente, cabecera)
    _gasto(
        cliente,
        cabecera,
        tienda,
        categorias["Arriendo del local"],
        "450000",
        gasto_fijo_id=arriendo["id"],
    )
    despues = _resumen(cliente, cabecera)

    assert arriendo["pendiente"] is True
    assert antes["fijos_pendientes"] == ["Arriendo del local"]
    assert despues["fijos_pendientes"] == []
    assert despues["fijos_pct"] == "100.0"
    # 450.000 de fijos con un margen bruto del 44 %
    assert despues["punto_de_equilibrio"] == "1022727"


def test_presupuesto_contra_lo_real(
    cliente: TestClient, encabezados: Encabezados, tienda: Tienda, categorias: dict[str, Any]
) -> None:
    cabecera = encabezados(*CONTADORA)
    transporte = categorias["Transporte y domicilios"]
    cliente.put(
        f"/api/gastos/presupuestos/{MES}",
        json={"lineas": [{"categoria_id": str(transporte.id), "valor": "120000"}]},
        headers=cabecera,
    )
    _gasto(cliente, cabecera, tienda, transporte, "142000")

    linea = _resumen(cliente, cabecera)["por_categoria"][0]

    assert (linea["presupuesto"], linea["real"]) == ("120000.00", "142000.00")
    assert linea["diferencia"] == "22000.00"
    assert linea["diferencia_pct"] == "18.3"


def test_copiar_el_presupuesto_del_mes_anterior(
    cliente: TestClient, encabezados: Encabezados, categorias: dict[str, Any]
) -> None:
    cabecera = encabezados(*CONTADORA)
    anterior = Periodo.mes(HOY.year, HOY.month).mes_anterior().desde.strftime("%Y-%m")
    cliente.put(
        f"/api/gastos/presupuestos/{anterior}",
        json={"lineas": [{"categoria_id": str(categorias["Sueldos"].id), "valor": "900000"}]},
        headers=cabecera,
    )

    copia = cliente.post(f"/api/gastos/presupuestos/{MES}/copiar-anterior", headers=cabecera)

    assert copia.status_code == 204
    assert _resumen(cliente, cabecera)["presupuesto_total"] == "900000.00"


def test_historico_del_anio(cliente: TestClient, encabezados: Encabezados) -> None:
    meses = cliente.get(
        f"/api/gastos/historico?anio={HOY.year}", headers=encabezados("gastos.ver")
    ).json()

    assert [m["mes"] for m in meses][-1] == MES
    assert len(meses) == HOY.month


def test_el_vendedor_no_ve_los_gastos(cliente: TestClient, encabezados: Encabezados) -> None:
    respuesta = cliente.get("/api/gastos/resumen", headers=encabezados("ventas.crear"))

    assert respuesta.status_code == 403


def test_periodos() -> None:
    diciembre = Periodo.mes(2026, 12)

    assert (diciembre.desde.day, diciembre.hasta.day) == (1, 31)
    assert diciembre.mes_anterior() == Periodo.mes(2026, 11)
    assert Periodo.mes(2026, 3).mes_anterior().hasta.day == 28
    assert punto_de_equilibrio(Decimal(1539000), Decimal(44)) == Decimal(3497727)
    assert punto_de_equilibrio(Decimal(1539000), Decimal(0)) is None


def test_un_gasto_fijo_no_se_registra_dos_veces_en_el_mes(
    cliente: TestClient, encabezados: Encabezados, tienda: Tienda, categorias: dict[str, Any]
) -> None:
    cabecera = encabezados(*CONTADORA)
    categoria = categorias["Arriendo del local"]
    arriendo = cliente.post(
        "/api/gastos/fijos",
        json={
            "descripcion": "Arriendo del local",
            "categoria_id": str(categoria.id),
            "valor": "450000",
            "dia_del_mes": 1,
            "medio_pago": "EFECTIVO",
        },
        headers=cabecera,
    ).json()

    primero = _gasto(cliente, cabecera, tienda, categoria, "450000", gasto_fijo_id=arriendo["id"])
    repetido = _gasto(cliente, cabecera, tienda, categoria, "450000", gasto_fijo_id=arriendo["id"])
    cliente.post(
        f"/api/gastos/{primero.json()['id']}/anular",
        json={"motivo": "Se registró con el valor equivocado"},
        headers=cabecera,
    )
    corregido = _gasto(cliente, cabecera, tienda, categoria, "460000", gasto_fijo_id=arriendo["id"])

    assert primero.status_code == 201
    assert repetido.status_code == 409
    assert primero.json()["numero"] in repetido.json()["detail"]
    assert corregido.status_code == 201


def _linea(categoria: CategoriaGasto, valor: str) -> dict[str, str]:
    return {"categoria_id": str(categoria.id), "valor": valor}


def test_guardar_el_presupuesto_reemplaza_el_del_mes(
    cliente: TestClient, encabezados: Encabezados, tienda: Tienda, categorias: dict[str, Any]
) -> None:
    cabecera = encabezados(*CONTADORA)
    transporte = categorias["Transporte y domicilios"]
    arriendo = categorias["Arriendo del local"]
    url = f"/api/gastos/presupuestos/{MES}"
    cliente.put(
        url,
        json={"lineas": [_linea(transporte, "120000"), _linea(arriendo, "450000")]},
        headers=cabecera,
    )
    cliente.put(url, json={"lineas": [_linea(arriendo, "460000")]}, headers=cabecera)
    solo_arriendo = _resumen(cliente, cabecera)
    cliente.put(url, json={"lineas": []}, headers=cabecera)
    vacio = _resumen(cliente, cabecera)

    assert [(c["categoria"], c["presupuesto"]) for c in solo_arriendo["por_categoria"]] == [
        ("Arriendo del local", "460000.00")
    ]
    assert solo_arriendo["presupuesto_total"] == "460000.00"
    assert vacio["presupuesto_total"] is None
