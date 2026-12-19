"""Base de los PDF de Everest: encabezado con los datos de la empresa, pie y tablas.

Con fpdf2, que es Python puro: no necesita librerías del sistema operativo y la imagen de
Docker sigue siendo liviana.
"""

import io
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from everest_api.modulos.nucleo.modelos import Empresa

FUENTES = Path(__file__).parent / "fuentes"
BOGOTA = ZoneInfo("America/Bogota")
# Los colores de la interfaz: azul noche de la barra lateral y azul principal
AZUL_NOCHE = (30, 42, 74)
AZUL = (46, 124, 246)
GRIS = (100, 110, 130)
GRIS_CLARO = (238, 241, 246)


def pesos(valor: Decimal) -> str:
    """$1.234.567, como se escribe en Colombia. Los centavos solo si existen."""
    entero = valor.quantize(Decimal(1))
    texto = f"{entero:,.0f}".replace(",", ".")
    if valor != entero:
        texto += "," + f"{abs(valor) % 1:.2f}"[2:]
    return f"${texto}"


def fecha_hora(momento: datetime) -> str:
    return (
        momento.astimezone(BOGOTA)
        .strftime("%d/%m/%Y %I:%M %p")
        .replace("AM", "a. m.")
        .replace("PM", "p. m.")
    )


class DocumentoPDF(FPDF):
    def __init__(
        self,
        empresa: Empresa,
        titulo: str,
        numero: str,
        horizontal: bool = False,
        logo: bytes | None = None,
    ) -> None:
        super().__init__(orientation="L" if horizontal else "P", format="Letter", unit="mm")
        self.empresa = empresa
        self.titulo = titulo
        self.numero = numero
        self.logo = logo
        self.add_font("Lato", "", FUENTES / "Lato-Regular.ttf")
        self.add_font("Lato", "B", FUENTES / "Lato-Bold.ttf")
        self.set_auto_page_break(auto=True, margin=22)
        self.set_margins(16, 16, 16)
        self.set_title(f"{titulo} {numero}")
        self.set_author(empresa.nombre)
        self.set_creator("Everest ERP")
        self.add_page()

    def _poner_logo(self) -> float:
        """Dibuja el logo a la izquierda y devuelve cuánto ocupa a lo ancho."""
        if not self.logo:
            return 0
        alto = 16.0
        imagen = self.image(io.BytesIO(self.logo), x=16, y=14, h=alto)
        return float(imagen.rendered_width) + 4

    def header(self) -> None:
        margen = 16 + self._poner_logo()
        # Nombre y datos no invaden la columna del título y el número, a la derecha
        ancho = self.w - 76 - margen - 2
        self.set_xy(margen, 16)
        self.set_font("Lato", "B", 18)
        self.set_text_color(*AZUL_NOCHE)
        nombre = self._cabe(self.empresa.nombre.upper(), ancho)
        self.cell(ancho, 8, nombre, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_font("Lato", "", 9)
        self.set_text_color(*GRIS)
        lineas = [
            [
                f"NIT {self.empresa.nit}" if self.empresa.nit else None,
                self.empresa.direccion,
            ],
            [self.empresa.ciudad, self.empresa.telefono, self.empresa.correo],
        ]
        for datos in lineas:
            texto = " · ".join(d for d in datos if d)
            if texto:
                self.set_x(margen)
                self.cell(ancho, 4.5, self._cabe(texto, ancho), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

        # Título y número a la derecha, en la misma altura del nombre
        self.set_xy(-76, 16)
        self.set_font("Lato", "", 9)
        self.cell(60, 5, self.titulo.upper(), align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_x(-76)
        self.set_font("Lato", "B", 16)
        self.set_text_color(*AZUL)
        self.cell(60, 8, self.numero, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_y(36)
        self.set_draw_color(*AZUL)
        self.set_line_width(0.6)
        self.line(16, self.get_y(), self.w - 16, self.get_y())
        self.ln(5)

    def footer(self) -> None:
        self.set_y(-15)
        self.set_font("Lato", "", 8)
        self.set_text_color(*GRIS)
        self.cell(0, 5, f"Página {self.page_no()} de {{nb}} · Generado por Everest ERP", align="C")

    def etiqueta_valor(self, etiqueta: str, valor: str, ancho: float) -> None:
        y = self.get_y()
        x = self.get_x()
        self.set_font("Lato", "", 8)
        self.set_text_color(*GRIS)
        self.cell(ancho, 4, etiqueta.upper())
        self.set_xy(x, y + 4)
        self.set_font("Lato", "B", 10)
        self.set_text_color(*AZUL_NOCHE)
        self.multi_cell(ancho, 5, valor or "—")
        self.set_xy(x + ancho, y)

    def tabla(
        self,
        encabezados: list[str],
        filas: list[list[str]],
        anchos: list[float],
        derecha: set[int],
        destacar_ultima: bool = False,
    ) -> None:
        """Tabla con el encabezado repetido en cada página y textos recortados a su celda."""
        self.c_margin = 2  # aire entre columnas: un número a la derecha no se pega al texto

        def encabezado() -> None:
            self.set_font("Lato", "B", 8)
            self.set_fill_color(*AZUL_NOCHE)
            self.set_text_color(255, 255, 255)
            for i, texto in enumerate(encabezados):
                self.cell(
                    anchos[i],
                    8,
                    self._cabe(texto.upper(), anchos[i]),
                    fill=True,
                    align="R" if i in derecha else "L",
                )
            self.ln()
            self.set_font("Lato", "", 9)
            self.set_text_color(*AZUL_NOCHE)

        encabezado()
        for n, fila in enumerate(filas):
            if self.will_page_break(7):
                self.add_page()
                encabezado()
            self.set_fill_color(*(GRIS_CLARO if n % 2 else (255, 255, 255)))
            if destacar_ultima and n == len(filas) - 1:
                self.set_font("Lato", "B", 9)
                self.set_fill_color(*GRIS_CLARO)
            for i, texto in enumerate(fila):
                self.cell(
                    anchos[i],
                    7,
                    self._cabe(texto, anchos[i]),
                    fill=True,
                    align="R" if i in derecha else "L",
                )
            self.ln()

    def _cabe(self, texto: str, ancho: float) -> str:
        """Recorta con puntos suspensivos lo que no cabe en la celda."""
        disponible = ancho - 2 * self.c_margin
        if self.get_string_width(texto) <= disponible:
            return texto
        while texto and self.get_string_width(texto + "…") > disponible:
            texto = texto[:-1]
        return texto + "…"

    def totales(self, lineas: list[tuple[str, str, bool]]) -> None:
        """Bloque de totales alineado a la derecha; las líneas marcadas van destacadas."""
        self.ln(3)
        for etiqueta, valor, destacada in lineas:
            self.set_x(self.w - 16 - 90)
            self.set_font("Lato", "B" if destacada else "", 12 if destacada else 9)
            self.set_text_color(*(AZUL if destacada else AZUL_NOCHE))
            self.cell(55, 7 if destacada else 6, etiqueta, align="R")
            self.cell(
                35, 7 if destacada else 6, valor, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT
            )

    def nota(self, texto: str) -> None:
        self.ln(4)
        self.set_font("Lato", "", 8)
        self.set_text_color(*GRIS)
        self.multi_cell(0, 4, texto)

    def bytes(self) -> bytes:
        return bytes(self.output())
