"""Proyecciones a 12 meses sobre el modelo compartido (pantalla 10)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.proyecciones import estados, modelo
from everest_api.modulos.proyecciones.esquemas import (
    AjusteImpulsorCrear,
    AjusteImpulsorHistorial,
    Balance,
    Base,
    ClaveImpulsor,
    EstadosDeResultados,
    FlujoDeCajaMensual,
    Precision,
    Proyeccion,
    PuntoDeEquilibrio,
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


@router.put("/impulsores/{clave}")
def ajustar_impulsor(
    clave: ClaveImpulsor, datos: AjusteImpulsorCrear, sesion: SesionBD, actor: PuedeVer
) -> Base:
    """Fija un impulsor a mano, con su justificación. Reemplaza el ajuste anterior."""
    return modelo.ajustar_impulsor(sesion, clave, datos, actor)


@router.delete("/impulsores/{clave}")
def restablecer_impulsor(clave: ClaveImpulsor, sesion: SesionBD, actor: PuedeVer) -> Base:
    """Vuelve al valor calculado con los datos. El ajuste queda en el historial."""
    return modelo.restablecer_impulsor(sesion, clave, actor)


@router.get("/impulsores/historial")
def historial_ajustes(sesion: SesionBD, _: PuedeVer) -> list[AjusteImpulsorHistorial]:
    return modelo.historial_ajustes(sesion)


@router.get("/proyeccion")
def proyeccion(sesion: SesionBD, _: PuedeVer) -> Proyeccion:
    return estados.proyeccion(sesion)


@router.get("/precision")
def precision(sesion: SesionBD, _: PuedeVer) -> Precision:
    return modelo.precision(sesion)


@router.get("/estado-de-resultados")
def estado_de_resultados(
    sesion: SesionBD, _: PuedeVer, meses: Annotated[int, Query(ge=1, le=24)] = 6
) -> EstadosDeResultados:
    return estados.estados_de_resultados(sesion, meses)


@router.get("/punto-de-equilibrio")
def punto_de_equilibrio(sesion: SesionBD, _: PuedeVer) -> PuntoDeEquilibrio:
    return estados.punto_de_equilibrio(sesion)


@router.get("/balance")
def balance(sesion: SesionBD, _: PuedeVer) -> Balance:
    return estados.balance(sesion)


@router.get("/flujo-de-caja")
def flujo_de_caja(
    sesion: SesionBD, _: PuedeVer, meses: Annotated[int, Query(ge=1, le=24)] = 5
) -> FlujoDeCajaMensual:
    return estados.flujo_de_caja(sesion, meses)
