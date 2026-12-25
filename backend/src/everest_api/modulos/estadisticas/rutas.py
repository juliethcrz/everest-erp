"""Estadísticas: qué viene pasando (pantalla 9).

Casi todo aquí es margen y ganancia, así que además de ver estadísticas hay que poder ver
costos. Cada bloque es un endpoint para que la pantalla cargue por partes.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from everest_api.core.esquemas import Pagina
from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.estadisticas import clientes, productos, recaudo, territorio, ventas
from everest_api.modulos.estadisticas.esquemas import (
    ClienteDetalle,
    Clientes,
    ComoCompran,
    Estacionalidad,
    Evolucion,
    Inventario,
    OrdenClientes,
    OrdenProductos,
    Productos,
    Pulso,
    RecaudoYRiesgo,
    TerritorioEstadistica,
)
from everest_api.modulos.estadisticas.periodo import (
    Rango,
    Vista,
    mes_ancla,
    meses_disponibles,
    resolver,
)

router = APIRouter(
    prefix="/api/estadisticas",
    tags=["estadisticas"],
    dependencies=[
        Depends(requiere_permiso("estadisticas.ver")),
        Depends(requiere_permiso("costos.ver")),
    ],
)

Mes = Annotated[
    str | None,
    Query(description="AAAA-MM; sin él, el mes en curso", examples=["2026-11"]),
]


def _rango(sesion: SesionBD, vista: Vista = Vista.MES, mes: Mes = None) -> Rango:
    return resolver(sesion, vista, mes)


RangoPedido = Annotated[Rango, Depends(_rango)]


@router.get("/meses")
def meses(sesion: SesionBD) -> list[str]:
    """Los meses que se pueden elegir, del más reciente al más antiguo."""
    return meses_disponibles(sesion)


@router.get("/pulso")
def pulso(sesion: SesionBD, rango: RangoPedido) -> Pulso:
    return ventas.pulso(sesion, rango)


@router.get("/evolucion")
def evolucion(sesion: SesionBD, mes: Mes = None) -> Evolucion:
    return ventas.evolucion(sesion, mes_ancla(mes))


@router.get("/estacionalidad")
def estacionalidad(sesion: SesionBD) -> Estacionalidad:
    return ventas.estacionalidad(sesion)


@router.get("/productos")
def productos_del_periodo(
    sesion: SesionBD,
    rango: RangoPedido,
    orden: OrdenProductos = OrdenProductos.GANANCIA,
    limite: Annotated[int, Query(ge=1, le=50)] = 10,
) -> Productos:
    return productos.productos(sesion, rango, orden, limite)


@router.get("/inventario")
def inventario(sesion: SesionBD) -> Inventario:
    return productos.inventario(sesion)


@router.get("/como-compran")
def como_compran(sesion: SesionBD, rango: RangoPedido) -> ComoCompran:
    return productos.como_compran(sesion, rango)


@router.get("/clientes")
def resumen_clientes(sesion: SesionBD, rango: RangoPedido) -> Clientes:
    return clientes.clientes(sesion, rango)


@router.get("/clientes/detalle")
def detalle_clientes(
    sesion: SesionBD,
    orden: OrdenClientes = OrdenClientes.GANANCIA,
    limite: Annotated[int, Query(ge=1, le=100)] = 25,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[ClienteDetalle]:
    filas, total = clientes.detalle(sesion, orden, limite, desplazamiento)
    return Pagina(elementos=filas, total=total)


@router.get("/territorio")
def territorio_del_periodo(sesion: SesionBD, rango: RangoPedido) -> TerritorioEstadistica:
    return territorio.territorio(sesion, rango)


@router.get("/recaudo")
def recaudo_y_riesgo(sesion: SesionBD, rango: RangoPedido) -> RecaudoYRiesgo:
    return recaudo.recaudo(sesion, rango)
