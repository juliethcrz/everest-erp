"""Leer lo que llegue: .xlsx, .xls o .csv, con los encabezados donde estén.

Los archivos reales no vienen limpios: tienen títulos arriba, columnas en otro orden,
nombres como «Costo_Unit» o «CANT.\\nINV.», montos como «$1.250.000» y fechas que Excel
guardó como número. Este módulo convierte todo eso en filas con valores de Python.
"""

import csv
import io
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

import xlrd
from openpyxl import load_workbook

from everest_api.core.errores import ErrorDeNegocio

type Celda = str | int | float | Decimal | date | datetime | bool | None

CELDAS = (str, int, float, Decimal, date, datetime, bool)
TAMANO_MAXIMO = 5 * 1024 * 1024  # 5 MB: un año de ventas de Everest pesa menos de 1 MB
FILAS_MAXIMAS = 5000
FILAS_PARA_BUSCAR_ENCABEZADO = 15
EXCEL_EPOCA = date(1899, 12, 30)


def normalizar(texto: object) -> str:
    """«Código_Prod» y «codigo prod» son lo mismo: sin tildes, minúsculas, sin signos."""
    plano = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", plano.lower()).split())


@dataclass
class Hoja:
    nombre: str
    filas: list[list[Celda]]


def leer(contenido: bytes, nombre_archivo: str) -> list[Hoja]:
    if len(contenido) > TAMANO_MAXIMO:
        raise ErrorDeNegocio(
            "El archivo supera el tamaño máximo de 5 MB. Divida la información en varios archivos"
        )
    if not contenido:
        raise ErrorDeNegocio("El archivo está vacío")
    extension = nombre_archivo.rsplit(".", 1)[-1].lower() if "." in nombre_archivo else ""
    try:
        if extension in ("xlsx", "xlsm"):
            return _leer_xlsx(contenido)
        if extension == "xls":
            return _leer_xls(contenido)
        if extension in ("csv", "txt"):
            return [Hoja("CSV", _leer_csv(contenido))]
    except ErrorDeNegocio:
        raise
    except Exception:
        raise ErrorDeNegocio(
            "No se pudo leer el archivo. Ábralo en Excel, guárdelo de nuevo e intente otra vez"
        ) from None
    raise ErrorDeNegocio("El archivo debe ser .xlsx, .xls o .csv")


def _leer_xlsx(contenido: bytes) -> list[Hoja]:
    # read_only no carga el libro entero en memoria; data_only trae el valor, no la fórmula
    libro = load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
    hojas = []
    for ws in libro.worksheets:
        filas: list[list[Celda]] = []
        for fila in ws.iter_rows(values_only=True):
            # Texto enriquecido, horas o fórmulas de tabla se leen como texto
            filas.append([c if c is None or isinstance(c, CELDAS) else str(c) for c in fila])
            if len(filas) > FILAS_MAXIMAS + FILAS_PARA_BUSCAR_ENCABEZADO:
                break
        hojas.append(Hoja(ws.title, filas))
    libro.close()
    return hojas


def _leer_xls(contenido: bytes) -> list[Hoja]:
    libro = xlrd.open_workbook(file_contents=contenido)
    hojas = []
    for hoja in libro.sheets():
        filas: list[list[Celda]] = []
        for r in range(min(hoja.nrows, FILAS_MAXIMAS + FILAS_PARA_BUSCAR_ENCABEZADO + 1)):
            fila: list[Celda] = []
            for c in range(hoja.ncols):
                celda = hoja.cell(r, c)
                if celda.ctype == xlrd.XL_CELL_DATE:
                    fila.append(xlrd.xldate_as_datetime(celda.value, libro.datemode))
                elif celda.ctype == xlrd.XL_CELL_EMPTY:
                    fila.append(None)
                else:
                    fila.append(celda.value)
            filas.append(fila)
        hojas.append(Hoja(hoja.name, filas))
    return hojas


def _leer_csv(contenido: bytes) -> list[list[Celda]]:
    try:
        texto = contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = contenido.decode("latin-1")  # lo que guarda Excel en Windows en español
    try:
        dialecto = csv.Sniffer().sniff(texto[:4096], delimiters=",;\t")
        separador = dialecto.delimiter
    except csv.Error:
        separador = ";" if texto.count(";") > texto.count(",") else ","
    filas: list[list[Celda]] = []
    for fila in csv.reader(io.StringIO(texto), delimiter=separador):
        filas.append([c if c.strip() else None for c in fila])
        if len(filas) > FILAS_MAXIMAS + FILAS_PARA_BUSCAR_ENCABEZADO:
            break
    return filas


# --- Valores en formato colombiano -------------------------------------------------


class ValorInvalido(ValueError):
    pass


def vacio(valor: Celda) -> bool:
    return valor is None or (isinstance(valor, str) and not valor.strip())


def texto(valor: Celda) -> str:
    """Un número de Excel como 3104567890.0 vuelve a ser «3104567890»."""
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    if isinstance(valor, datetime | date):
        return valor.strftime("%d/%m/%Y")
    return str(valor).strip()


_MILES_PUNTO = re.compile(r"^-?\d{1,3}(\.\d{3})+$")
_MILES_COMA = re.compile(r"^-?\d{1,3}(,\d{3})+$")


def pesos(valor: Celda) -> Decimal:
    """«$1.250.000», «1.250.000,50», «1250000» o 1250000.0 son el mismo número."""
    if isinstance(valor, bool):
        raise ValorInvalido("no es un monto")
    if isinstance(valor, int | float | Decimal):
        return Decimal(str(valor)).quantize(Decimal("0.01"))
    limpio = re.sub(r"[\s$]|COP", "", texto(valor), flags=re.IGNORECASE)
    if "." in limpio and "," in limpio:
        # El último separador es el decimal: «1.250.000,50» o «1,250,000.50»
        decimal = "," if limpio.rfind(",") > limpio.rfind(".") else "."
        miles = "." if decimal == "," else ","
        limpio = limpio.replace(miles, "").replace(decimal, ".")
    elif _MILES_PUNTO.match(limpio):
        limpio = limpio.replace(".", "")
    elif _MILES_COMA.match(limpio):
        limpio = limpio.replace(",", "")
    else:
        limpio = limpio.replace(",", ".")
    try:
        return Decimal(limpio).quantize(Decimal("0.01"))
    except InvalidOperation:
        raise ValorInvalido(f"«{texto(valor)}» no es un monto") from None


def entero(valor: Celda) -> int:
    numero = pesos(valor)
    if numero != numero.to_integral_value():
        raise ValorInvalido(f"«{texto(valor)}» debe ser un número entero")
    return int(numero)


def porcentaje(valor: Celda) -> Decimal:
    """«10 %», «10» y 0,1 (como lo guarda Excel una celda con formato de porcentaje)."""
    numero = pesos(texto(valor).replace("%", "")) if isinstance(valor, str) else pesos(valor)
    if 0 < numero < 1:
        numero *= 100
    return numero.quantize(Decimal("0.01"))


_FORMATOS_FECHA = ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%y", "%d.%m.%Y", "%Y/%m/%d")


def fecha(valor: Celda) -> date:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if isinstance(valor, int | float) and not isinstance(valor, bool) and 20000 < valor < 80000:
        return EXCEL_EPOCA + timedelta(days=int(valor))  # Excel guarda días desde 1899
    plano = texto(valor).split(" ")[0]
    for formato in _FORMATOS_FECHA:
        try:
            return datetime.strptime(plano, formato).date()
        except ValueError:
            continue
    raise ValorInvalido(f"«{texto(valor)}» no es una fecha (formato día/mes/año)")


def si_o_no(valor: Celda) -> bool:
    return normalizar(valor) in {"si", "s", "x", "1", "true", "verdadero", "yes"}
