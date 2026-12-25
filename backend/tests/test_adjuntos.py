"""Adjuntos: comprobantes de compras y gastos, y el logo de la empresa (RF-056, RF-003)."""

import io
import uuid
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from everest_api.core.almacenamiento import AlmacenLocal
from everest_api.core.errores import ErrorDeNegocio
from everest_api.modulos.adjuntos import archivos, servicio
from everest_api.modulos.adjuntos.modelos import Adjunto
from everest_api.modulos.gastos.modelos import CategoriaGasto
from tests.conftest import Encabezados
from tests.test_clientes import Tienda
from tests.test_clientes import tienda as tienda  # noqa: F401  (fixture)
from tests.test_gastos import _gasto
from tests.test_gastos import categorias as categorias  # noqa: F401  (fixture)

CONTADORA = ("gastos.ver", "gastos.registrar")


@pytest.fixture(autouse=True)
def almacen(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AlmacenLocal:
    local = AlmacenLocal(str(tmp_path))
    monkeypatch.setattr(servicio, "obtener_almacen", lambda: local)
    return local


def foto(ancho: int = 3000, alto: int = 2000, formato: str = "JPEG", gps: bool = False) -> bytes:
    imagen = Image.new("RGB", (ancho, alto), (200, 120, 40))
    salida = io.BytesIO()
    if gps:
        exif = Image.Exif()
        exif[0x010F] = "Telefono de prueba"  # marca del celular
        exif[0x8825] = {2: (4.0, 36.0, 0.0)}  # latitud
        imagen.save(salida, formato, exif=exif)
    else:
        imagen.save(salida, formato)
    return salida.getvalue()


PDF = b"%PDF-1.4\n1 0 obj << /Type /Catalog >> endobj\ntrailer << /Root 1 0 R >>\n%%EOF"


@pytest.fixture
def gasto_id(
    cliente: TestClient,
    encabezados: Encabezados,
    tienda: Tienda,
    categorias: dict[str, CategoriaGasto],
) -> str:
    cabecera = encabezados(*CONTADORA)
    respuesta = _gasto(cliente, cabecera, tienda, categorias["Sueldos"], "50000")
    assert respuesta.status_code == 201
    return str(respuesta.json()["id"])


def subir(
    cliente: TestClient,
    cabecera: dict[str, str],
    contenido: bytes,
    nombre: str = "factura.jpg",
    entidad: str = "GASTO",
    entidad_id: str | None = None,
) -> Any:
    datos = {"entidad": entidad} | ({"entidad_id": entidad_id} if entidad_id else {})
    return cliente.post(
        "/api/adjuntos",
        data=datos,
        files={"archivo": (nombre, contenido, "application/octet-stream")},
        headers=cabecera,
    )


# --- Flujo completo por la API ----------------------------------------------------


def test_subir_listar_y_descargar_el_soporte_de_un_gasto(
    cliente: TestClient, encabezados: Encabezados, gasto_id: str
) -> None:
    cabecera = encabezados(*CONTADORA)

    subido = subir(cliente, cabecera, foto(), "Factura arriendo.png", entidad_id=gasto_id)

    assert subido.status_code == 201
    datos = subido.json()
    assert datos["nombre"] == "Factura arriendo.jpg"
    assert datos["tipo"] == "image/jpeg"
    lista = cliente.get(
        f"/api/adjuntos?entidad=GASTO&entidad_id={gasto_id}", headers=cabecera
    ).json()
    assert [a["id"] for a in lista] == [datos["id"]]
    descarga = cliente.get(f"/api/adjuntos/{datos['id']}/archivo", headers=cabecera)
    assert descarga.status_code == 200
    assert descarga.headers["content-type"] == "image/jpeg"
    assert descarga.headers["content-disposition"].startswith("attachment")
    assert descarga.headers["x-content-type-options"] == "nosniff"
    assert max(Image.open(io.BytesIO(descarga.content)).size) == archivos.LADO_COMPROBANTE


def test_un_pdf_se_guarda_tal_cual(
    cliente: TestClient, encabezados: Encabezados, gasto_id: str
) -> None:
    cabecera = encabezados(*CONTADORA)

    subido = subir(cliente, cabecera, PDF, "factura.pdf", entidad_id=gasto_id).json()

    descarga = cliente.get(f"/api/adjuntos/{subido['id']}/archivo", headers=cabecera)
    assert descarga.content == PDF


def test_eliminar_y_restaurar(cliente: TestClient, encabezados: Encabezados, gasto_id: str) -> None:
    cabecera = encabezados(*CONTADORA)
    adjunto_id = subir(cliente, cabecera, PDF, "f.pdf", entidad_id=gasto_id).json()["id"]
    listar = f"/api/adjuntos?entidad=GASTO&entidad_id={gasto_id}"

    assert cliente.delete(f"/api/adjuntos/{adjunto_id}", headers=cabecera).status_code == 200
    assert cliente.get(listar, headers=cabecera).json() == []
    restaurado = cliente.post(f"/api/adjuntos/{adjunto_id}/restaurar", headers=cabecera)
    assert restaurado.json()["activo"] is True
    assert len(cliente.get(listar, headers=cabecera).json()) == 1


def test_sin_permiso_no_se_sube_ni_se_ve(
    cliente: TestClient, encabezados: Encabezados, gasto_id: str
) -> None:
    contadora = encabezados(*CONTADORA)
    adjunto_id = subir(cliente, contadora, PDF, "f.pdf", entidad_id=gasto_id).json()["id"]
    vendedora = encabezados("ventas.crear")

    assert subir(cliente, vendedora, PDF, "f.pdf", entidad_id=gasto_id).status_code == 403
    descarga = cliente.get(f"/api/adjuntos/{adjunto_id}/archivo", headers=vendedora)
    assert descarga.status_code == 403
    assert cliente.delete(f"/api/adjuntos/{adjunto_id}", headers=vendedora).status_code == 403


def test_no_se_adjunta_a_un_registro_que_no_existe(
    cliente: TestClient, encabezados: Encabezados
) -> None:
    cabecera = encabezados("compras.registrar")

    respuesta = subir(cliente, cabecera, PDF, entidad="COMPRA", entidad_id=str(uuid.uuid4()))

    assert respuesta.status_code == 404


def test_maximo_diez_por_registro(
    cliente: TestClient, encabezados: Encabezados, gasto_id: str
) -> None:
    cabecera = encabezados(*CONTADORA)
    for _ in range(servicio.MAX_POR_REGISTRO):
        assert subir(cliente, cabecera, PDF, "f.pdf", entidad_id=gasto_id).status_code == 201

    assert subir(cliente, cabecera, PDF, "f.pdf", entidad_id=gasto_id).status_code == 422


def test_un_archivo_cambiado_en_el_almacen_no_se_entrega(
    cliente: TestClient,
    encabezados: Encabezados,
    gasto_id: str,
    sesion: Session,
    almacen: AlmacenLocal,
) -> None:
    cabecera = encabezados(*CONTADORA)
    adjunto_id = subir(cliente, cabecera, PDF, "f.pdf", entidad_id=gasto_id).json()["id"]
    adjunto = sesion.get(Adjunto, uuid.UUID(adjunto_id))
    assert adjunto is not None
    almacen.guardar(adjunto.clave, PDF + b"alterado", "application/pdf")

    descarga = cliente.get(f"/api/adjuntos/{adjunto_id}/archivo", headers=cabecera)

    assert descarga.status_code == 422


def test_el_logo_nuevo_reemplaza_al_anterior_y_lo_ve_cualquiera(
    cliente: TestClient, encabezados: Encabezados
) -> None:
    admin = encabezados("configuracion.gestionar")
    primero = subir(cliente, admin, foto(800, 400, "PNG"), "logo.png", entidad="EMPRESA")
    segundo = subir(cliente, admin, foto(300, 300, "PNG"), "logo2.png", entidad="EMPRESA")
    assert primero.status_code == segundo.status_code == 201

    logo = cliente.get("/api/adjuntos/logo", headers=encabezados("ventas.crear"))

    assert logo.status_code == 200
    assert logo.headers["content-type"] == "image/png"
    assert Image.open(io.BytesIO(logo.content)).size == (300, 300)


def test_el_logo_no_puede_ser_un_pdf(cliente: TestClient, encabezados: Encabezados) -> None:
    admin = encabezados("configuracion.gestionar")

    assert subir(cliente, admin, PDF, "logo.pdf", entidad="EMPRESA").status_code == 422


# --- Revisión de los archivos -------------------------------------------------------


def test_la_foto_pierde_la_ubicacion_y_los_datos_del_celular() -> None:
    original = foto(800, 600, gps=True)
    assert Image.open(io.BytesIO(original)).getexif()

    limpio = archivos.limpiar(original, es_logo=False)

    assert not Image.open(io.BytesIO(limpio.contenido)).getexif()


def test_se_mira_el_contenido_no_la_extension() -> None:
    with pytest.raises(ErrorDeNegocio, match="Formatos admitidos"):
        archivos.limpiar(b"<script>alert(1)</script>", es_logo=False)


def test_solo_se_decodifican_los_formatos_aceptados() -> None:
    # Un TIFF nunca llega a Pillow por la firma; esto cubre el caso de que esa revisión
    # cambie: el decodificador de TIFF no se usa nunca
    tiff = io.BytesIO()
    Image.new("RGB", (10, 10)).save(tiff, "TIFF")

    with pytest.raises(ErrorDeNegocio, match="dañada"):
        archivos._abrir_imagen(tiff.getvalue())


def test_rechaza_pdf_con_codigo_activo() -> None:
    malicioso = PDF.replace(b"/Type /Catalog", b"/Type /Catalog /OpenAction << /JS (x) >>")

    with pytest.raises(ErrorDeNegocio, match="elementos activos"):
        archivos.limpiar(malicioso, es_logo=False)


def test_rechaza_archivos_de_mas_de_5_mb() -> None:
    with pytest.raises(ErrorDeNegocio, match="5 MB"):
        archivos.limpiar(b"%PDF-" + b"0" * archivos.MAX_BYTES, es_logo=False)


def test_rechaza_una_imagen_que_explota_al_abrirla() -> None:
    # Pocos kilobytes en disco, pero 100 millones de píxeles en memoria
    bomba = foto(10_000, 10_000, "PNG")
    assert len(bomba) < archivos.MAX_BYTES

    with pytest.raises(ErrorDeNegocio, match="dañada o es demasiado grande"):
        archivos.limpiar(bomba, es_logo=False)


def test_rechaza_una_imagen_danada() -> None:
    with pytest.raises(ErrorDeNegocio, match="dañada"):
        archivos.limpiar(b"\xff\xd8\xff" + b"basura" * 100, es_logo=False)


@pytest.mark.parametrize(
    "clave",
    ["../../etc/passwd", "gasto/../../x.pdf", "gasto/abc/def.pdf", "/gasto/x.pdf"],
)
def test_el_almacen_no_escribe_fuera_de_su_carpeta(almacen: AlmacenLocal, clave: str) -> None:
    with pytest.raises(ValueError):
        almacen.guardar(clave, b"x", "text/plain")


def test_el_nombre_visible_se_limpia() -> None:
    assert servicio._nombre_seguro("../../<script>.exe", "pdf") == "script.pdf"
    assert servicio._nombre_seguro(None, "jpg") == "archivo.jpg"
    assert (
        servicio._nombre_seguro("Recibo de Samytex – dic.png", "jpg") == "Recibo de Samytex dic.jpg"
    )


def test_los_pdf_llevan_el_logo_cuando_existe(
    cliente: TestClient, encabezados: Encabezados, sesion: Session
) -> None:
    from everest_api.modulos.configuracion.servicio import obtener_empresa
    from everest_api.modulos.documentos.pdf import DocumentoPDF

    assert servicio.logo_en_bytes(sesion) is None
    admin = encabezados("configuracion.gestionar")
    subir(cliente, admin, foto(400, 200, "PNG"), "logo.png", entidad="EMPRESA")
    logo = servicio.logo_en_bytes(sesion)
    assert logo is not None

    con_logo = DocumentoPDF(obtener_empresa(sesion), "Prueba", "X-1", logo=logo).bytes()
    sin_logo = DocumentoPDF(obtener_empresa(sesion), "Prueba", "X-1").bytes()

    assert b"/Subtype /Image" in con_logo
    assert b"/Subtype /Image" not in sin_logo


def test_la_pantalla_de_ingreso_ve_la_marca_sin_sesion(
    cliente: TestClient, encabezados: Encabezados
) -> None:
    sin_logo = cliente.get("/api/configuracion/marca").json()
    assert sin_logo["logo_version"] is None
    assert cliente.get("/api/configuracion/marca/logo").status_code == 404

    subir(
        cliente,
        encabezados("configuracion.gestionar"),
        foto(300, 120, "PNG"),
        "logo.png",
        entidad="EMPRESA",
    )

    assert cliente.get("/api/configuracion/marca").json()["logo_version"]
    logo = cliente.get("/api/configuracion/marca/logo")
    assert logo.status_code == 200
    assert logo.headers["content-type"] == "image/png"
    assert Image.open(io.BytesIO(logo.content)).size == (300, 120)


def test_el_logo_pierde_el_espacio_vacio_que_lo_rodea() -> None:
    # Un dibujo de 200×100 en medio de un lienzo transparente de 800×800
    lienzo = Image.new("RGBA", (800, 800), (0, 0, 0, 0))
    lienzo.paste(Image.new("RGBA", (200, 100), (19, 37, 74, 255)), (300, 350))
    salida = io.BytesIO()
    lienzo.save(salida, "PNG")

    limpio = archivos.limpiar(salida.getvalue(), es_logo=True)

    ancho, alto = Image.open(io.BytesIO(limpio.contenido)).size
    # Solo queda el dibujo más un margen pequeño
    assert 200 <= ancho <= 212 and 100 <= alto <= 112


def test_el_logo_para_fondos_oscuros_es_aparte(
    cliente: TestClient, encabezados: Encabezados
) -> None:
    admin = encabezados("configuracion.gestionar")
    subir(cliente, admin, foto(300, 120, "PNG"), "claro.png", entidad="EMPRESA")
    subir(cliente, admin, foto(120, 120, "PNG"), "oscuro.png", entidad="LOGO_OSCURO")

    marca = cliente.get("/api/configuracion/marca").json()
    claro = cliente.get("/api/configuracion/marca/logo")
    oscuro = cliente.get("/api/configuracion/marca/logo?fondo=oscuro")

    assert marca["logo_version"] != marca["logo_oscuro_version"]
    assert Image.open(io.BytesIO(claro.content)).size == (300, 120)
    assert Image.open(io.BytesIO(oscuro.content)).size == (120, 120)


def test_el_logo_pierde_las_sombras_suaves() -> None:
    lienzo = Image.new("RGBA", (400, 400), (0, 0, 0, 0))
    lienzo.paste(Image.new("RGBA", (360, 360), (0, 0, 0, 40)), (20, 20))  # sombra
    lienzo.paste(Image.new("RGBA", (100, 100), (255, 255, 255, 255)), (150, 150))
    salida = io.BytesIO()
    lienzo.save(salida, "PNG")

    limpio = Image.open(io.BytesIO(archivos.limpiar(salida.getvalue(), es_logo=True).contenido))

    assert limpio.size[0] <= 106
    esquina = limpio.getpixel((0, 0))
    assert isinstance(esquina, tuple)
    assert esquina[3] == 0
