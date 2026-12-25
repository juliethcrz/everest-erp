"""Plantillas de importación (RF-061): columnas correctas, listas desplegables e instrucciones."""

import io

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from everest_api.modulos.importacion.campos import Campo

AZUL_NOCHE = "1E2A4A"
FILAS_CON_LISTA = 2000

INSTRUCCIONES = {
    "productos": [
        "Una fila por producto. Las existencias entran al inventario como saldo inicial.",
        "Si el código ya existe en el catálogo, esa fila no se importa y el sistema lo indica.",
        "Los montos pueden ir como 95000, 95.000 o $95.000.",
    ],
    "clientes": [
        "Una fila por cliente. Nombre, celular y municipio son obligatorios.",
        "El municipio se busca en el listado del DANE; si hay dos con el mismo nombre, "
        "indique también el departamento.",
        "El celular puede repetirse entre clientes.",
    ],
    "ventas": [
        "Una fila por producto vendido. Las filas del mismo cliente en el mismo día se "
        "convierten en una sola venta.",
        "Importe primero los productos y los clientes: la venta los busca por nombre o código.",
        "Las ventas importadas no descuentan inventario: las existencias actuales ya las reflejan.",
        "Si un cliente tiene saldo pendiente, regístrelo en «Pendiente»: se genera su cuenta "
        "en cartera.",
    ],
}


def plantilla(tipo: str, campos: list[Campo]) -> bytes:
    libro = Workbook()
    datos = libro.active
    assert datos is not None
    datos.title = "Datos"
    relleno = PatternFill("solid", fgColor=AZUL_NOCHE)
    for j, campo in enumerate(campos, start=1):
        letra = get_column_letter(j)
        celda = datos.cell(
            row=1, column=j, value=campo.titulo + (" *" if campo.obligatorio else "")
        )
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = relleno
        celda.alignment = Alignment(horizontal="center", wrap_text=True)
        if campo.ayuda:
            celda.comment = Comment(campo.ayuda, "Everest ERP")
        ejemplo = datos.cell(row=2, column=j, value=campo.ejemplo)
        ejemplo.font = Font(italic=True, color="646E82")
        datos.column_dimensions[letra].width = max(14, len(campo.titulo) + 6)
        if campo.lista:
            validacion = DataValidation(
                type="list", formula1='"' + ",".join(campo.lista) + '"', allow_blank=True
            )
            validacion.error = f"Seleccione un valor de la lista: {', '.join(campo.lista)}"
            datos.add_data_validation(validacion)
            validacion.add(f"{letra}2:{letra}{FILAS_CON_LISTA}")
    datos.freeze_panes = "A2"

    ayuda = libro.create_sheet("Instrucciones")
    ayuda["A1"] = f"Cómo llenar la plantilla de {tipo}"
    ayuda["A1"].font = Font(bold=True, size=14, color=AZUL_NOCHE)
    fila = 3
    for linea in INSTRUCCIONES[tipo] + [
        "La fila 2 es un ejemplo: reemplácela o elimínela.",
        "Las columnas con * son obligatorias. El orden de las columnas puede cambiarse.",
    ]:
        ayuda.cell(row=fila, column=1, value=f"• {linea}")
        fila += 1
    fila += 1
    for j, titulo in enumerate(("Columna", "Obligatoria", "Qué va", "También se reconoce como"), 1):
        celda = ayuda.cell(row=fila, column=j, value=titulo)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = relleno
    for campo in campos:
        fila += 1
        ayuda.cell(row=fila, column=1, value=campo.titulo)
        ayuda.cell(row=fila, column=2, value="Sí" if campo.obligatorio else "No")
        ayuda.cell(row=fila, column=3, value=campo.ayuda)
        ayuda.cell(row=fila, column=4, value=", ".join(campo.sinonimos))
    for letra, ancho in zip("ABCD", (24, 12, 60, 45), strict=True):
        ayuda.column_dimensions[letra].width = ancho

    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()
