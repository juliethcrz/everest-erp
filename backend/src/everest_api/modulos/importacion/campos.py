"""Cómo se reconoce cada columna del archivo y cómo se reporta lo que falla."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from everest_api.core.errores import ErrorDeNegocio
from everest_api.modulos.importacion.esquemas import ErrorDeFila
from everest_api.modulos.importacion.lectura import (
    FILAS_MAXIMAS,
    FILAS_PARA_BUSCAR_ENCABEZADO,
    Celda,
    Hoja,
    ValorInvalido,
    normalizar,
    vacio,
)


@dataclass(frozen=True)
class Campo:
    clave: str
    titulo: str  # el encabezado de la plantilla
    sinonimos: tuple[str, ...] = ()
    obligatorio: bool = False
    ayuda: str = ""
    ejemplo: Celda = None
    lista: tuple[str, ...] | None = None  # valores para la lista desplegable
    convertir: Callable[[Celda], Any] | None = None

    def nombres(self) -> set[str]:
        return {normalizar(n) for n in (self.titulo, self.clave, *self.sinonimos)}


@dataclass
class Fila:
    numero: int  # como la ve la usuaria en Excel
    valores: dict[str, Any]


@dataclass
class Lectura:
    hoja: str
    fila_encabezado: int
    columnas: dict[str, str]  # clave → encabezado original
    ignoradas: list[str]
    filas: list[Fila] = field(default_factory=list)
    errores: list[ErrorDeFila] = field(default_factory=list)

    def error(self, fila: int, columna: str | None, mensaje: str) -> None:
        self.errores.append(ErrorDeFila(fila=fila, columna=columna, mensaje=mensaje))

    @property
    def filas_con_error(self) -> set[int]:
        return {e.fila for e in self.errores}


def _encabezado(hoja: Hoja, campos: list[Campo]) -> tuple[int, dict[str, int], list[str]]:
    """La fila con más columnas reconocidas, entre las primeras 15: los archivos reales
    traen títulos, logos o totales encima de la tabla."""
    mejor: tuple[int, dict[str, int], list[str]] = (-1, {}, [])
    for i, fila in enumerate(hoja.filas[:FILAS_PARA_BUSCAR_ENCABEZADO]):
        encontrados: dict[str, int] = {}
        ignoradas = []
        for j, celda in enumerate(fila):
            if vacio(celda):
                continue
            nombre = normalizar(celda)
            campo = next((c for c in campos if nombre in c.nombres()), None)
            if campo is not None and campo.clave not in encontrados:
                encontrados[campo.clave] = j
            else:
                ignoradas.append(str(celda).strip())
        if len(encontrados) > len(mejor[1]):
            mejor = (i, encontrados, ignoradas)
    return mejor


def leer_tabla(hojas: list[Hoja], campos: list[Campo], hoja_pedida: str | None) -> Lectura:
    candidatas = [h for h in hojas if hoja_pedida is None or h.nombre == hoja_pedida]
    if not candidatas:
        raise ErrorDeNegocio(f"El archivo no tiene una hoja llamada «{hoja_pedida}»")
    # Con varias hojas, la que mejor se parece a lo que se importa
    hoja, (fila, columnas, ignoradas) = max(
        ((h, _encabezado(h, campos)) for h in candidatas), key=lambda par: len(par[1][1])
    )
    faltan = [c for c in campos if c.obligatorio and c.clave not in columnas]
    if fila < 0 or faltan:
        detalle = "; ".join(
            f"«{c.titulo}» (puede llamarse {', '.join(c.sinonimos[:3]) or c.titulo})"
            for c in faltan
        )
        raise ErrorDeNegocio(f"No se encontraron las columnas obligatorias: {detalle}")
    encabezados = hoja.filas[fila]
    lectura = Lectura(
        hoja=hoja.nombre,
        fila_encabezado=fila + 1,
        columnas={clave: str(encabezados[j]).strip() for clave, j in columnas.items()},
        ignoradas=ignoradas,
    )
    por_clave = {c.clave: c for c in campos}
    datos = hoja.filas[fila + 1 :]
    if len(datos) > FILAS_MAXIMAS:
        raise ErrorDeNegocio(
            f"El archivo tiene más de {FILAS_MAXIMAS} filas. Divida la información en varios "
            "archivos"
        )
    for k, celdas in enumerate(datos):
        numero = fila + k + 2
        crudo = {clave: celdas[j] if j < len(celdas) else None for clave, j in columnas.items()}
        # Una fila sin ninguno de los datos obligatorios es un renglón vacío o de totales
        if all(vacio(crudo.get(c.clave)) for c in campos if c.obligatorio):
            continue
        valores: dict[str, Any] = {}
        for clave, valor in crudo.items():
            campo = por_clave[clave]
            if vacio(valor):
                if campo.obligatorio:
                    lectura.error(numero, campo.titulo, "Está vacía y es obligatoria")
                valores[clave] = None
                continue
            try:
                valores[clave] = campo.convertir(valor) if campo.convertir else valor
            except ValorInvalido as error:
                lectura.error(numero, campo.titulo, str(error))
                valores[clave] = None
        lectura.filas.append(Fila(numero, valores))
    return lectura
