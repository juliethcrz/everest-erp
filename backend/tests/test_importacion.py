import io
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from everest_api.modulos.cartera.modelos import CuentaPorCobrar
from everest_api.modulos.catalogo.modelos import Variante
from everest_api.modulos.finanzas.resultado import BOGOTA
from everest_api.modulos.importacion.lectura import ValorInvalido, fecha, pesos, porcentaje
from everest_api.modulos.inventario.modelos import Lote, Movimiento, TipoMovimiento
from everest_api.modulos.nucleo.modelos import Secuencia
from everest_api.modulos.terceros.modelos import Tercero
from everest_api.modulos.ventas.modelos import Venta
from tests.conftest import Encabezados
from tests.test_clientes import Tienda
from tests.test_clientes import tienda as tienda  # noqa: F401  (fixture)

IMPORTADORA = ("datos.importar",)
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


# --- Formatos colombianos ----------------------------------------------------------


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("$1.250.000", "1250000.00"),
        ("1.250.000,50", "1250000.50"),
        ("1,250,000.50", "1250000.50"),
        ("95000", "95000.00"),
        ("95.000", "95000.00"),
        ("95000,5", "95000.50"),
        (1250000.0, "1250000.00"),
        (" $ 30.000 COP", "30000.00"),
    ],
)
def test_montos_como_los_escriben(entrada: Any, esperado: str) -> None:
    assert pesos(entrada) == Decimal(esperado)


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("15/11/2026", date(2026, 11, 15)),
        ("15-11-2026", date(2026, 11, 15)),
        ("2026-11-15", date(2026, 11, 15)),
        (46341, date(2026, 11, 15)),  # así guarda Excel la fecha cuando pierde el formato
        (datetime(2026, 11, 15, 16, 30), date(2026, 11, 15)),
    ],
)
def test_fechas_como_las_escriben(entrada: Any, esperado: date) -> None:
    assert fecha(entrada) == esperado


def test_porcentaje_de_celda_o_de_texto() -> None:
    assert porcentaje(0.1) == Decimal("10.00")  # celda de Excel con formato de porcentaje
    assert porcentaje("10 %") == Decimal("10.00")
    assert porcentaje(15) == Decimal("15.00")


def test_lo_que_no_es_monto_se_reporta() -> None:
    with pytest.raises(ValorInvalido):
        pesos("ciento veinte")


# --- Archivos ----------------------------------------------------------------------


def _xlsx(filas: list[list[Any]], titulo: list[Any] | None = None, hoja: str = "Hoja1") -> bytes:
    libro = Workbook()
    ws = libro.active
    assert ws is not None
    ws.title = hoja
    if titulo:
        ws.append(titulo)
        ws.append([])
    for fila in filas:
        ws.append(fila)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _subir(
    cliente: TestClient,
    cabecera: dict[str, str],
    tipo: str,
    contenido: bytes,
    paso: str = "vista-previa",
    nombre: str = "datos.xlsx",
    **formulario: str,
) -> Any:
    return cliente.post(
        f"/api/importacion/{tipo}/{paso}",
        files={"archivo": (nombre, contenido, XLSX)},
        data=formulario,
        headers=cabecera,
    )


@pytest.fixture
def cabecera(encabezados: Encabezados, tienda: Tienda) -> dict[str, str]:
    tienda.sesion.add(Secuencia(codigo="VENTA", prefijo="VTA"))
    tienda.sesion.flush()
    return encabezados(*IMPORTADORA)


# Así se llaman las columnas en BD_INVENTARIO de Sistema_ERP_Everest.xlsx
INVENTARIO: list[list[Any]] = [
    [
        "Codigo",
        "Nombre",
        "Categoria",
        "Costo",
        "Precio",
        "Stock_Actual",
        "Stock_Minimo",
        "Valor_Inventario",
    ],
    ["COB-101", "Cobija Burbuja", "Cobijas", "$30.000", "$95.000", 10, 3, 300000],
    ["SAB-101", "Sábana Royal", "Sábanas", 24000, 58000, 0, 2, 0],
]


def test_productos_desde_el_inventario_viejo(
    cliente: TestClient, cabecera: dict[str, str], sesion: Session
) -> None:
    archivo = _xlsx(INVENTARIO, titulo=["INVENTARIO EVEREST · noviembre"])

    vista = _subir(cliente, cabecera, "productos", archivo).json()
    resultado = _subir(cliente, cabecera, "productos", archivo, "confirmar").json()

    # El título de arriba no estorba: el encabezado está en la fila 3
    assert vista["fila_encabezado"] == 3
    assert vista["columnas_reconocidas"]["existencias"] == "Stock_Actual"
    assert vista["columnas_ignoradas"] == ["Valor_Inventario"]
    assert (vista["registros"], vista["filas_con_error"]) == (2, 0)
    assert vista["resumen"]["Valor del inventario inicial"] == "$300.000"
    assert resultado["creados"] == 2
    variante = sesion.scalars(select(Variante).where(Variante.sku == "COB-101-01")).one()
    assert variante.precio_venta == 95000
    lote = sesion.scalars(select(Lote).where(Lote.variante_id == variante.id)).one()
    assert (lote.cantidad_disponible, lote.costo_unitario, lote.origen_tipo) == (
        10,
        Decimal(30000),
        "SALDO_INICIAL",
    )
    movimiento = sesion.scalars(
        select(Movimiento).where(Movimiento.variante_id == variante.id)
    ).one()
    assert movimiento.tipo == TipoMovimiento.ENTRADA_SALDO_INICIAL


def test_productos_con_errores_y_solo_las_validas(
    cliente: TestClient, cabecera: dict[str, str]
) -> None:
    archivo = _xlsx(
        [
            ["Código", "Nombre", "Categoría", "Precio", "Costo", "Existencias"],
            ["TOA-1", "Toalla grande", "Toallas", 40000, 15000, 5],
            ["TOA-1", "Toalla repetida", "Toallas", 40000, 15000, 5],
            ["TOA-2", "Toalla sin costo", "Toallas", 40000, None, 5],
            ["TOA-3", "Toalla rara", "Toallas", "cuarenta", 15000, 5],
        ]
    )

    vista = _subir(cliente, cabecera, "productos", archivo).json()
    todo = _subir(cliente, cabecera, "productos", archivo, "confirmar")
    validas = _subir(
        cliente, cabecera, "productos", archivo, "confirmar", solo_validas="true"
    ).json()

    mensajes = {e["fila"]: e["mensaje"] for e in vista["errores"]}
    assert mensajes == {
        3: "Repetido: ya está en la fila 2",
        4: "Si hay existencias, hace falta el costo",
        5: "«cuarenta» no es un monto",
    }
    assert todo.status_code == 422  # con errores no entra nada, salvo que se pida
    assert (validas["creados"], validas["filas_omitidas"]) == (1, 3)


def test_clientes_con_municipio_del_dane(
    cliente: TestClient, cabecera: dict[str, str], sesion: Session
) -> None:
    # Así se llaman en BD_CLIENTES: «Ciudad» y «Telefono»
    archivo = _xlsx(
        [
            ["Nombre", "Ciudad", "Departamento", "Telefono", "Cedula", "Autoriza datos"],
            ["Rosa Pinzón", "Tunja", None, "311 222 3344", "24123456", "Sí"],
            ["Ana Ruiz", "bogota", None, "+57 3001112233", None, "No"],
            ["Luz Vargas", "Granada", None, "3105556677", None, None],
            ["Nubia Cely", "Granada", "Meta", "3105556678", None, None],
            ["Sin celular", "Chiscas", None, "12345", None, None],
            ["Inventada", "Ciudad Gótica", None, "3109998877", None, None],
        ]
    )

    vista = _subir(cliente, cabecera, "clientes", archivo).json()
    _subir(cliente, cabecera, "clientes", archivo, "confirmar", solo_validas="true")

    mensajes = {e["fila"]: e["mensaje"] for e in vista["errores"]}
    assert mensajes[4].startswith("Hay un Granada en")  # existe en varios departamentos
    assert "Meta" in mensajes[4]
    assert mensajes[7] == "«Ciudad Gótica» no está en el listado del DANE"
    assert mensajes[6] == "El celular debe tener 10 dígitos y empezar por 3"
    assert vista["registros"] == 3
    rosa = sesion.scalars(select(Tercero).where(Tercero.nombre == "Rosa Pinzón")).one()
    assert (rosa.celular, rosa.municipio_codigo, rosa.numero_documento) == (
        "3112223344",
        "15001",
        "24123456",
    )
    assert rosa.autoriza_tratamiento_datos and rosa.fecha_autorizacion is not None
    ana = sesion.scalars(select(Tercero).where(Tercero.nombre == "Ana Ruiz")).one()
    assert ana.municipio_codigo == "11001"


def test_ventas_agrupadas_por_cliente_y_dia(
    cliente: TestClient, cabecera: dict[str, str], tienda: Tienda, sesion: Session
) -> None:
    tienda.cliente("Rosa Pinzón", celular="3112223344")
    tienda.cliente("Ana Ruiz", celular="3001112233")
    hace_un_mes = (datetime.now(BOGOTA) - timedelta(days=30)).strftime("%d/%m/%Y")
    # Así se llaman en BD_VENTAS de Sistema_ERP_Everest.xlsx
    archivo = _xlsx(
        [
            [
                "ID",
                "Fecha",
                "Cliente",
                "Codigo_Prod",
                "Qty",
                "Costo_Unit",
                "Precio_Unit",
                "Dcto_Pct",
                "Medio_Pago",
                "Pendiente",
                "Estado",
            ],
            [
                1,
                hace_un_mes,
                "Rosa Pinzón",
                "EDR-001-01",
                1,
                100000,
                200000,
                0,
                "Nequi",
                0,
                "Pagada",
            ],
            [
                2,
                hace_un_mes,
                "rosa pinzon",
                "EDR-001-02",
                2,
                40000,
                80000,
                0.1,
                "Nequi",
                50000,
                "Pagada",
            ],
            # Sin precio en el archivo: se usa el precio de lista
            [3, hace_un_mes, "Ana Ruiz", "EDR-001-01", 1, 100000, None, 0, "efectivo", 0, "Pagada"],
            [
                4,
                hace_un_mes,
                "Ana Ruiz",
                "EDR-001-02",
                1,
                40000,
                80000,
                0,
                "Efectivo",
                0,
                "Anulada",
            ],
        ]
    )

    vista = _subir(cliente, cabecera, "ventas", archivo).json()
    resultado = _subir(cliente, cabecera, "ventas", archivo, "confirmar").json()

    assert vista["errores"] == []
    assert vista["resumen"]["Ventas que se crean"] == "2"
    assert vista["resumen"]["Filas agrupadas en esas ventas"] == "3"
    assert vista["resumen"]["Filas anuladas que no se importan"] == "1"
    assert resultado["creados"] == 2
    rosa = sesion.scalars(select(Venta).where(Venta.cliente_nombre == "Rosa Pinzón")).one()
    assert len(rosa.items) == 2
    # 200.000 + 2 * 80.000 con 10 % de descuento = 344.000; quedó debiendo 50.000
    assert (rosa.total, rosa.costo_total) == (Decimal("344000.00"), Decimal("180000.00"))
    assert rosa.forma_pago == "CREDITO"
    cuenta = sesion.scalars(
        select(CuentaPorCobrar).where(CuentaPorCobrar.venta_id == rosa.id)
    ).one()
    assert cuenta.saldo == 50000
    assert sum(p.valor for p in rosa.pagos) == 294000
    # Las ventas viejas no tocan el inventario de hoy
    assert sesion.scalar(select(func.count()).select_from(Movimiento)) == 0


def test_una_linea_mala_deja_fuera_toda_su_venta(
    cliente: TestClient, cabecera: dict[str, str], tienda: Tienda
) -> None:
    tienda.cliente("Rosa Pinzón")
    archivo = _xlsx(
        [
            ["Fecha", "Cliente", "Producto", "Cantidad", "Costo unitario"],
            ["01/12/2026", "Rosa Pinzón", "EDR-001-01", 1, 100000],
            ["01/12/2026", "Rosa Pinzón", "NO-EXISTE", 1, 100000],
            ["01/12/2026", "Desconocida", "EDR-001-01", 1, 100000],
            ["02/12/2026", "Rosa Pinzón", "Edredón", 1, 100000],
        ]
    )

    vista = _subir(cliente, cabecera, "ventas", archivo).json()

    assert vista["registros"] == 0  # la venta de Rosa no se parte
    mensajes = {e["fila"]: e["mensaje"] for e in vista["errores"]}
    assert set(mensajes) == {2, 3, 4, 5}
    assert mensajes[2].startswith("Su venta tiene otra fila con error")
    assert mensajes[4].startswith("«Desconocida» no está registrado")
    # Dos variantes con el mismo nombre: hace falta el código para no adivinar
    assert mensajes[5] == "«Edredón» tiene 2 variantes: utilice el código"


def test_la_plantilla_se_llena_y_se_importa(cliente: TestClient, cabecera: dict[str, str]) -> None:
    plantilla = cliente.get("/api/importacion/clientes/plantilla", headers=cabecera)
    libro = load_workbook(io.BytesIO(plantilla.content))
    datos = libro["Datos"]

    assert libro.sheetnames == ["Datos", "Instrucciones"]
    assert datos["A1"].value == "Nombre *"
    assert len(datos.data_validations.dataValidation) == 2  # tipo de documento y autoriza
    # La fila de ejemplo de la plantilla se importa tal cual
    salida = io.BytesIO()
    libro.save(salida)
    vista = _subir(cliente, cabecera, "clientes", salida.getvalue()).json()
    assert (vista["registros"], vista["errores"]) == (1, [])


def test_csv_con_punto_y_coma_de_excel_en_espanol(
    cliente: TestClient, cabecera: dict[str, str]
) -> None:
    contenido = "Nombre;Municipio;Celular\nMarta Gómez;Chiscas;3104567890\n".encode("latin-1")

    vista = _subir(cliente, cabecera, "clientes", contenido, nombre="clientes.csv").json()

    assert vista["registros"] == 1
    assert vista["muestra"][0]["Nombre"] == "Marta Gómez"


@pytest.mark.parametrize(
    ("contenido", "nombre", "mensaje"),
    [
        (b"x" * (5 * 1024 * 1024 + 1), "grande.xlsx", "supera el tamaño máximo de 5 MB"),
        (b"MZ\x90\x00", "virus.exe", "debe ser .xlsx, .xls o .csv"),
        (b"no es un excel", "roto.xlsx", "No se pudo leer el archivo"),
        (b"Color;Talla\nazul;M\n", "otra.csv", "No se encontraron las columnas obligatorias"),
    ],
    ids=["muy grande", "extensión", "dañado", "sin columnas"],
)
def test_archivos_que_no_se_aceptan(
    cliente: TestClient, cabecera: dict[str, str], contenido: bytes, nombre: str, mensaje: str
) -> None:
    respuesta = _subir(cliente, cabecera, "clientes", contenido, nombre=nombre)

    assert respuesta.status_code == 422
    assert mensaje in respuesta.json()["detail"]


def test_sin_permiso(cliente: TestClient, encabezados: Encabezados) -> None:
    respuesta = cliente.get(
        "/api/importacion/productos/plantilla", headers=encabezados("ventas.crear")
    )

    assert respuesta.status_code == 403
