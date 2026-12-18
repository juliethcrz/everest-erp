"""Convierte un Informe en PDF (con el membrete de Everest) o en Excel (listo para filtrar)."""

import io
from datetime import date, datetime
from decimal import Decimal

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from everest_api.modulos.documentos.pdf import DocumentoPDF, fecha_hora, pesos
from everest_api.modulos.finanzas.resultado import BOGOTA
from everest_api.modulos.nucleo.modelos import Empresa
from everest_api.modulos.reportes.informe import Columna, Hoja, Informe, Tipo, Valor

AZUL_NOCHE = "1E2A4A"
GRIS_CLARO = "EEF1F6"
FORMATOS_EXCEL = {
    Tipo.PESOS: '"$"#,##0',
    Tipo.ENTERO: "#,##0",
    Tipo.PORCENTAJE: "0.0%",
    Tipo.FECHA: "dd/mm/yyyy",
    Tipo.FECHA_HORA: "dd/mm/yyyy hh:mm",
}
COLUMNAS_PARA_HORIZONTAL = 6
ANCHO_UTIL = {False: 183.9, True: 247.4}  # carta menos márgenes, vertical u horizontal


def texto(valor: Valor, tipo: Tipo) -> str:
    """Cómo se ve un valor en el PDF: pesos colombianos, fechas día/mes/año."""
    if valor is None:
        return "—"
    if tipo == Tipo.PESOS and isinstance(valor, int | Decimal):
        return pesos(Decimal(valor))
    if tipo == Tipo.PORCENTAJE and isinstance(valor, int | Decimal):
        return f"{Decimal(valor):.1f} %".replace(".", ",")
    if tipo == Tipo.ENTERO and isinstance(valor, int | Decimal):
        return f"{int(valor):,}".replace(",", ".")
    if isinstance(valor, datetime):
        return fecha_hora(valor)
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%Y")
    return str(valor)


# --- PDF --------------------------------------------------------------------------


def a_pdf(informe: Informe, empresa: Empresa, logo: bytes | None = None) -> bytes:
    anchas = any(len(h.columnas) > COLUMNAS_PARA_HORIZONTAL for h in informe.hojas)
    pdf = DocumentoPDF(empresa, informe.titulo, informe.codigo, horizontal=anchas, logo=logo)
    pdf.etiqueta_valor("Período", informe.periodo, 70)
    pdf.etiqueta_valor("Generado", fecha_hora(datetime.now(BOGOTA)), 60)
    pdf.ln(14)
    if informe.resumen:
        pdf.totales(
            [(etiqueta, texto(valor, tipo), False) for etiqueta, valor, tipo in informe.resumen]
        )
        pdf.ln(4)
    util = ANCHO_UTIL[anchas]
    for hoja in informe.hojas:
        pdf.set_font("Lato", "B", 11)
        pdf.cell(0, 9, hoja.titulo, new_x="LMARGIN", new_y="NEXT")
        pesos_columnas = sum(c.ancho for c in hoja.columnas)
        anchos = [util * c.ancho / pesos_columnas for c in hoja.columnas]
        derecha = {i for i, c in enumerate(hoja.columnas) if c.tipo not in (Tipo.TEXTO,)}
        filas = [
            [texto(v, c.tipo) for v, c in zip(f, hoja.columnas, strict=True)] for f in hoja.filas
        ]
        totales = _fila_de_totales(hoja)
        pdf.tabla(
            [c.nombre for c in hoja.columnas], filas + totales, anchos, derecha, bool(totales)
        )
        if not hoja.filas:
            pdf.nota("Sin movimientos en el período.")
        pdf.ln(5)
    if informe.nota:
        pdf.nota(informe.nota)
    return pdf.bytes()


def _fila_de_totales(hoja: Hoja) -> list[list[str]]:
    if not hoja.filas or not any(c.sumar for c in hoja.columnas):
        return []
    fila = []
    for i, columna in enumerate(hoja.columnas):
        if columna.sumar:
            total = sum(
                (Decimal(v) for f in hoja.filas if isinstance(v := f[i], int | Decimal)),
                Decimal(0),
            )
            fila.append(texto(total, columna.tipo))
        else:
            fila.append("TOTAL" if i == 0 else "")
    return [fila]


# --- Excel ------------------------------------------------------------------------


def _valor_excel(valor: Valor, tipo: Tipo) -> Valor:
    if tipo == Tipo.PORCENTAJE and isinstance(valor, int | Decimal):
        return Decimal(valor) / 100
    if isinstance(valor, datetime):
        # Excel no maneja zonas horarias: se guarda la hora de Bogotá
        return valor.astimezone(BOGOTA).replace(tzinfo=None)
    return valor


def _encabezado(ws: Worksheet, empresa: Empresa, informe: Informe, titulo: str) -> None:
    ws["A1"] = empresa.nombre
    ws["A1"].font = Font(bold=True, size=14, color=AZUL_NOCHE)
    ws["A2"] = f"{informe.titulo} · {titulo}"
    ws["A2"].font = Font(bold=True, size=11)
    ws["A3"] = f"{informe.codigo} · Período: {informe.periodo}"
    ws["A3"].font = Font(size=9, color="646E82")
    for celda in ("A1", "A2", "A3"):
        ws[celda].data_type = "s"


def _hoja(ws: Worksheet, empresa: Empresa, informe: Informe, hoja: Hoja) -> None:
    _encabezado(ws, empresa, informe, hoja.titulo)
    fila_titulos = 5
    relleno = PatternFill("solid", fgColor=AZUL_NOCHE)
    for j, columna in enumerate(hoja.columnas, start=1):
        celda = ws.cell(row=fila_titulos, column=j, value=columna.nombre)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = relleno
        celda.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(j)].width = max(12, 9 * columna.ancho + 4)
    for i, fila in enumerate(hoja.filas, start=fila_titulos + 1):
        for j, (valor, columna) in enumerate(zip(fila, hoja.columnas, strict=True), start=1):
            celda = ws.cell(row=i, column=j, value=_valor_excel(valor, columna.tipo))
            if columna.tipo == Tipo.TEXTO and isinstance(valor, str):
                # Un nombre que empiece por «=» no debe ejecutarse como fórmula
                celda.data_type = "s"
            if columna.tipo in FORMATOS_EXCEL:
                celda.number_format = FORMATOS_EXCEL[columna.tipo]
    ultima = fila_titulos + len(hoja.filas)
    if hoja.filas and any(c.sumar for c in hoja.columnas):
        total = ultima + 1
        ws.cell(row=total, column=1, value="TOTAL").font = Font(bold=True)
        for j, columna in enumerate(hoja.columnas, start=1):
            if columna.sumar:
                letra = get_column_letter(j)
                # SUBTOTAL respeta los filtros: si el contador filtra, el total se ajusta
                celda = ws.cell(
                    row=total,
                    column=j,
                    value=f"=SUBTOTAL(9,{letra}{fila_titulos + 1}:{letra}{ultima})",
                )
                celda.font = Font(bold=True)
                celda.number_format = FORMATOS_EXCEL.get(columna.tipo, "General")
    ws.freeze_panes = f"A{fila_titulos + 1}"
    if hoja.filas:
        ws.auto_filter.ref = f"A{fila_titulos}:{get_column_letter(len(hoja.columnas))}{ultima}"


def a_excel(informe: Informe, empresa: Empresa) -> bytes:
    libro = Workbook()
    primera = libro.active
    assert primera is not None
    if informe.resumen:
        primera.title = "Resumen"
        resumen = Hoja(
            "Resumen",
            [Columna("Concepto", ancho=4), Columna("Valor", Tipo.TEXTO, ancho=2)],
        )
        _hoja(primera, empresa, informe, resumen)
        for i, (etiqueta, valor, tipo) in enumerate(informe.resumen, start=6):
            primera.cell(row=i, column=1, value=etiqueta).data_type = "s"
            celda = primera.cell(row=i, column=2, value=_valor_excel(valor, tipo))
            if tipo in FORMATOS_EXCEL:
                celda.number_format = FORMATOS_EXCEL[tipo]
        hojas = informe.hojas
    else:
        primera.title = informe.hojas[0].titulo[:31] if informe.hojas else "Informe"
        if informe.hojas:
            _hoja(primera, empresa, informe, informe.hojas[0])
        hojas = informe.hojas[1:]
    for hoja in hojas:
        _hoja(libro.create_sheet(hoja.titulo[:31]), empresa, informe, hoja)
    libro.properties.creator = "Everest ERP"
    libro.properties.title = f"{informe.titulo} {informe.codigo}"
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()
