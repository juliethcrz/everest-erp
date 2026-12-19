import io
import zipfile
from datetime import datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from everest_api.modulos.finanzas.resultado import BOGOTA
from everest_api.modulos.reportes.catalogo import INFORMES
from tests.conftest import Encabezados
from tests.test_clientes import tienda as tienda  # noqa: F401  (fixture)
from tests.test_estadisticas import Linea, Negocio
from tests.test_estadisticas import negocio as negocio  # noqa: F401  (fixture)

CONTADORA = ("reportes.generar", "costos.ver")


@pytest.fixture
def con_ventas(negocio: Negocio) -> Negocio:
    # Un nombre que empieza por «=» es como se cuela una fórmula en un Excel
    traviesa = negocio.tienda.cliente('=HYPERLINK("http://x.co","clic")', municipio_codigo="15180")
    negocio.vender(traviesa, [Linea(negocio.cobija, 95000, 30000)])
    negocio.vender(negocio.tienda.cliente("Ana Ruiz"), [Linea(negocio.edredon, 200000, 120000)])
    return negocio


def _bajar(cliente: TestClient, cabecera: dict[str, str], ruta: str) -> Any:
    respuesta = cliente.get(f"/api/reportes/{ruta}", headers=cabecera)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta


def test_son_once_informes(cliente: TestClient, encabezados: Encabezados) -> None:
    lista = _bajar(cliente, encabezados(*CONTADORA), "").json()

    assert len(lista) == 11
    assert sum(1 for i in lista if i["en_el_paquete"]) == 6


@pytest.mark.parametrize("codigo", sorted(INFORMES))
@pytest.mark.parametrize("formato", ["PDF", "EXCEL"])
def test_cada_informe_sale_en_los_dos_formatos(
    cliente: TestClient, encabezados: Encabezados, con_ventas: Negocio, codigo: str, formato: str
) -> None:
    respuesta = _bajar(cliente, encabezados(*CONTADORA), f"{codigo}?formato={formato}")

    if formato == "PDF":
        assert respuesta.content.startswith(b"%PDF")
    else:
        libro = load_workbook(io.BytesIO(respuesta.content))
        assert libro.worksheets[0]["A1"].value == "Everest D'Home"
    assert respuesta.headers["cache-control"] == "private, no-store"


def test_el_libro_de_ventas_suma_con_formula_y_no_ejecuta_nombres(
    cliente: TestClient, encabezados: Encabezados, con_ventas: Negocio
) -> None:
    respuesta = _bajar(cliente, encabezados(*CONTADORA), "libro-de-ventas?formato=EXCEL")

    hoja = load_workbook(io.BytesIO(respuesta.content)).worksheets[0]
    assert [hoja.cell(5, j).value for j in (1, 3, 9)] == ["Número", "Clienta", "Total"]
    clientas = {hoja.cell(i, 3).value: hoja.cell(i, 3).data_type for i in (6, 7)}
    assert clientas['=HYPERLINK("http://x.co","clic")'] == "s"  # texto, no fórmula
    assert hoja.cell(8, 1).value == "TOTAL"
    assert hoja.cell(8, 9).value == "=SUBTOTAL(9,I6:I7)"
    mes = datetime.now(BOGOTA).strftime("%Y-%m")
    disposicion = respuesta.headers["content-disposition"]
    assert f'filename="LV-{mes} Libro de ventas.xlsx"' in disposicion


def test_nombre_con_tildes_para_el_navegador(cliente: TestClient, encabezados: Encabezados) -> None:
    respuesta = _bajar(cliente, encabezados(*CONTADORA), "auditoria")

    assert "filename*=UTF-8''AU-" in respuesta.headers["content-disposition"]
    assert "Auditor%C3%ADa.pdf" in respuesta.headers["content-disposition"]


def test_paquete_del_contador_y_su_rastro(
    cliente: TestClient, encabezados: Encabezados, con_ventas: Negocio
) -> None:
    cabecera = encabezados(*CONTADORA)
    pedido = ["estado-de-resultados", "libro-de-ventas", "cartera-por-edades"]

    respuesta = cliente.post("/api/reportes/paquete", json={"informes": pedido}, headers=cabecera)
    _bajar(cliente, cabecera, "balance")
    historial = _bajar(cliente, cabecera, "historial").json()

    nombres = sorted(zipfile.ZipFile(io.BytesIO(respuesta.content)).namelist())
    mes = datetime.now(BOGOTA).strftime("%Y-%m")
    assert nombres == [
        f"CE-{mes} Cartera por edades.xlsx",
        f"ER-{mes} Estado de resultados.pdf",
        f"LV-{mes} Libro de ventas.xlsx",
    ]
    assert [h["informe"] for h in historial] == ["balance", "paquete"]
    assert (historial[1]["formato"], historial[1]["archivos"]) == ("ZIP", 3)
    assert historial[1]["detalle"] == ", ".join(pedido)


@pytest.mark.parametrize(
    ("informes", "estado"),
    [(["balance", "balance"], 422), (["no-existe"], 404)],
    ids=["repetido", "inexistente"],
)
def test_paquete_invalido(
    cliente: TestClient, encabezados: Encabezados, informes: list[str], estado: int
) -> None:
    respuesta = cliente.post(
        "/api/reportes/paquete", json={"informes": informes}, headers=encabezados(*CONTADORA)
    )

    assert respuesta.status_code == estado


def test_resumen_del_mes(
    cliente: TestClient, encabezados: Encabezados, con_ventas: Negocio
) -> None:
    resumen = _bajar(cliente, encabezados(*CONTADORA), "resumen").json()

    assert (resumen["vendido"], resumen["numero_ventas"], resumen["clientas"]) == (
        "295000.00",
        2,
        2,
    )
    assert (resumen["ganancia_bruta"], resumen["margen_bruto_pct"]) == ("145000.00", "49.2")
    assert resumen["entro_a_caja"] == "295000.00"


@pytest.mark.parametrize("permisos", [("reportes.generar",), ("costos.ver",)])
def test_permisos(cliente: TestClient, encabezados: Encabezados, permisos: tuple[str, ...]) -> None:
    assert cliente.get("/api/reportes/balance", headers=encabezados(*permisos)).status_code == 403
