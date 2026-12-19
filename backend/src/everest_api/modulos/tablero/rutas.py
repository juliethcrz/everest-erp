from typing import Annotated

from fastapi import APIRouter, Depends, Query

from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.tablero import alertas, servicio
from everest_api.modulos.tablero.esquemas import (
    Actividad,
    Alerta,
    MesCaja,
    MesVentas,
    ParticipacionCategoria,
    ProductoQueMueve,
    Resumen,
    Segmentacion,
    Territorio,
    TipoPeriodo,
)

router = APIRouter(prefix="/api/tablero", tags=["tablero"])

PuedeVer = Annotated[UsuarioActual, Depends(requiere_permiso("dashboard.ver"))]
Meses = Annotated[int, Query(ge=1, le=24)]


def _ve_costos(usuario: UsuarioActual) -> bool:
    return "costos.ver" in usuario.permisos


@router.get("/resumen")
def resumen(sesion: SesionBD, usuario: PuedeVer, periodo: TipoPeriodo = TipoPeriodo.MES) -> Resumen:
    return servicio.resumen(sesion, periodo, _ve_costos(usuario))


@router.get("/historial")
def historial(sesion: SesionBD, usuario: PuedeVer, meses: Meses = 6) -> list[MesVentas]:
    return servicio.historial(sesion, meses, _ve_costos(usuario))


@router.get("/flujo-de-caja")
def flujo_de_caja(sesion: SesionBD, _: PuedeVer, meses: Meses = 6) -> list[MesCaja]:
    return servicio.flujo_mensual(sesion, meses)


@router.get("/categorias")
def categorias(
    sesion: SesionBD, _: PuedeVer, periodo: TipoPeriodo = TipoPeriodo.MES
) -> list[ParticipacionCategoria]:
    return servicio.mezcla_categorias(sesion, periodo)


@router.get("/productos")
def productos(
    sesion: SesionBD,
    _: PuedeVer,
    periodo: TipoPeriodo = TipoPeriodo.MES,
    limite: Annotated[int, Query(ge=1, le=20)] = 7,
) -> list[ProductoQueMueve]:
    return servicio.productos_que_mueven(sesion, periodo, limite)


@router.get("/territorio")
def territorio(
    sesion: SesionBD,
    _: PuedeVer,
    periodo: Annotated[
        TipoPeriodo | None, Query(description="Sin periodo: toda la historia del negocio")
    ] = None,
) -> Territorio:
    return servicio.territorio(sesion, periodo)


@router.get("/segmentacion")
def segmentacion(sesion: SesionBD, _: PuedeVer) -> Segmentacion:
    return servicio.segmentacion(sesion)


@router.get("/alertas")
def listar_alertas(sesion: SesionBD, usuario: PuedeVer) -> list[Alerta]:
    return alertas.generar(sesion, _ve_costos(usuario))


@router.get("/actividad")
def actividad(
    sesion: SesionBD, _: PuedeVer, limite: Annotated[int, Query(ge=1, le=50)] = 10
) -> list[Actividad]:
    return alertas.actividad(sesion, limite)
