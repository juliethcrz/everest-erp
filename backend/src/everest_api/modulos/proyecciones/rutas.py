"""Proyecciones a 12 meses sobre el modelo compartido (pantalla 10)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.proyecciones import modelo
from everest_api.modulos.proyecciones.esquemas import (
    Base,
    Escenario,
    MesProyectado,
    Supuestos,
    SupuestosActualizar,
)

router = APIRouter(
    prefix="/api/proyecciones",
    tags=["proyecciones"],
    dependencies=[Depends(requiere_permiso("costos.ver"))],
)

PuedeVer = Annotated[UsuarioActual, Depends(requiere_permiso("proyecciones.ver"))]


@router.get("/base")
def base(sesion: SesionBD, _: PuedeVer) -> Base:
    return modelo.base(sesion)


@router.get("/supuestos")
def supuestos(sesion: SesionBD, _: PuedeVer) -> Supuestos:
    return modelo.supuestos(sesion)


@router.patch("/supuestos")
def guardar_supuestos(datos: SupuestosActualizar, sesion: SesionBD, actor: PuedeVer) -> Supuestos:
    return modelo.guardar_supuestos(sesion, datos, actor)


@router.get("/escenarios/{escenario}")
def escenario(escenario: Escenario, sesion: SesionBD, _: PuedeVer) -> list[MesProyectado]:
    fila = modelo.supuestos(sesion)
    return modelo.proyectar(
        modelo.base(sesion),
        modelo.crecimiento(fila, escenario),
        fila.retiro_mensual,
        fila.reinversion_mensual,
    )
