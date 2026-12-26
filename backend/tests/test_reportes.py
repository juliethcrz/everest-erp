import io
import zipfile
from datetime import datetime
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from everest_api.core import correo as correo_modulo
from everest_api.core.correo import BANDEJA_DE_PRUEBA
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
    assert [hoja.cell(5, j).value for j in (1, 3, 9)] == ["Número", "Cliente", "Total"]
    clientes = {hoja.cell(i, 3).value: hoja.cell(i, 3).data_type for i in (6, 7)}
    assert clientes['=HYPERLINK("http://x.co","clic")'] == "s"  # texto, no fórmula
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

    assert (resumen["ventas"], resumen["numero_ventas"], resumen["clientes"]) == (
        "295000.00",
        2,
        2,
    )
    assert (resumen["utilidad_bruta"], resumen["margen_bruto_pct"]) == ("145000.00", "49.2")
    assert resumen["flujo_neto_de_caja"] == "295000.00"
    assert resumen["en_curso"] is True
    # Seis meses hasta el elegido, el último con las ventas del mes
    assert len(resumen["ultimos_meses"]) == 6
    assert resumen["ultimos_meses"][-1]["ventas"] == "295000.00"


def test_cada_informe_tiene_su_grupo(cliente: TestClient, encabezados: Encabezados) -> None:
    lista = _bajar(cliente, encabezados(*CONTADORA), "").json()

    grupos = {i["codigo"]: i["grupo"] for i in lista}
    assert grupos["estado-de-resultados"] == grupos["balance"] == "FINANCIEROS"
    assert {i["grupo"] for i in lista} == {
        "FINANCIEROS",
        "OPERACION",
        "INVENTARIO",
        "CLIENTES",
        "CONTROL",
    }


def test_vista_previa_sin_rastro(
    cliente: TestClient, encabezados: Encabezados, con_ventas: Negocio
) -> None:
    cabecera = encabezados(*CONTADORA)

    vista = _bajar(cliente, cabecera, "libro-de-ventas/vista").json()

    hoja = vista["hojas"][0]
    assert vista["titulo"] == "Libro de ventas"
    assert hoja["total_filas"] == 2 == len(hoja["filas"])
    total = hoja["columnas"].index(next(c for c in hoja["columnas"] if c["nombre"] == "Total"))
    assert Decimal(hoja["totales"][total]) == 295000
    # Ver no es descargar: no queda en el historial
    assert _bajar(cliente, cabecera, "historial").json() == []


def test_enviar_el_paquete_al_contador(
    cliente: TestClient, encabezados: Encabezados, con_ventas: Negocio
) -> None:
    BANDEJA_DE_PRUEBA.clear()
    cabecera = encabezados(*CONTADORA)

    respuesta = cliente.post(
        "/api/reportes/paquete/enviar",
        json={
            "informes": ["estado-de-resultados", "libro-de-ventas"],
            "para": "contadora@estudio.co",
            "mensaje": "Quedo atenta a sus comentarios",
        },
        headers=cabecera,
    )

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["enviado_a"] == "contadora@estudio.co"
    correo = BANDEJA_DE_PRUEBA[-1]
    assert correo.para == "contadora@estudio.co"
    assert "Quedo atenta" in correo.texto
    adjunto = correo.adjuntos[0]
    assert adjunto.tipo == "application/zip"
    assert len(zipfile.ZipFile(io.BytesIO(adjunto.contenido)).namelist()) == 2
    historial = _bajar(cliente, cabecera, "historial").json()
    assert historial[0]["enviado_a"] == "contadora@estudio.co"


def test_si_el_correo_falla_no_queda_como_enviado(
    cliente: TestClient,
    encabezados: Encabezados,
    con_ventas: Negocio,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(correo_modulo, "enviar", lambda _: False)
    cabecera = encabezados(*CONTADORA)

    respuesta = cliente.post(
        "/api/reportes/paquete/enviar",
        json={"informes": ["balance"], "para": "contadora@estudio.co"},
        headers=cabecera,
    )

    assert respuesta.status_code == 502
    assert _bajar(cliente, cabecera, "historial").json() == []


def test_correo_del_contador_invalido(cliente: TestClient, encabezados: Encabezados) -> None:
    respuesta = cliente.post(
        "/api/reportes/paquete/enviar",
        json={"informes": ["balance"], "para": "sin-arroba"},
        headers=encabezados(*CONTADORA),
    )

    assert respuesta.status_code == 422


@pytest.mark.parametrize("permisos", [("reportes.generar",), ("costos.ver",)])
def test_permisos(cliente: TestClient, encabezados: Encabezados, permisos: tuple[str, ...]) -> None:
    assert cliente.get("/api/reportes/balance", headers=encabezados(*permisos)).status_code == 403
