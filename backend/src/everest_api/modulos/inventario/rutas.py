import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from everest_api.core.esquemas import Pagina
from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.inventario import ajustes, panorama, servicio
from everest_api.modulos.inventario.esquemas import (
    AjusteCrear,
    AjusteSalida,
    Existencia,
    FichaInventario,
    FiltroExistencias,
    Kardex,
    PaginaExistencias,
    PanoramaInventario,
    SedeSalida,
)

router = APIRouter(prefix="/api/inventario", tags=["inventario"])

PuedeVer = Annotated[UsuarioActual, Depends(requiere_permiso("inventario.ver"))]


def _ve_costos(usuario: UsuarioActual) -> bool:
    # Un vendedor ve cuánto hay, pero no cuánto costó: el margen es información del negocio
    return "costos.ver" in usuario.permisos


@router.get("/sedes")
def listar_sedes(sesion: SesionBD, _: PuedeVer) -> list[SedeSalida]:
    return [SedeSalida.model_validate(s) for s in servicio.listar_sedes(sesion)]


@router.get("/existencias")
def listar_existencias(
    sesion: SesionBD,
    usuario: PuedeVer,
    sede_id: uuid.UUID,
    buscar: Annotated[str | None, Query(max_length=60)] = None,
    solo_bajo_minimo: bool = False,
    limite: Annotated[int, Query(ge=1, le=100)] = 25,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[Existencia]:
    existencias, total = servicio.listar_existencias(
        sesion, sede_id, buscar, solo_bajo_minimo, _ve_costos(usuario), limite, desplazamiento
    )
    return Pagina(elementos=existencias, total=total)


@router.get("/productos")
def productos_en_bodega(
    sesion: SesionBD,
    usuario: PuedeVer,
    sede_id: uuid.UUID,
    buscar: Annotated[str | None, Query(max_length=60)] = None,
    filtro: FiltroExistencias | None = None,
    categoria_id: uuid.UUID | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 25,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
) -> PaginaExistencias:
    """Existencias de la pantalla de inventario: estado, valor y ventas de cada variante."""
    return panorama.listar(
        sesion, sede_id, buscar, filtro, categoria_id, _ve_costos(usuario), limite, desplazamiento
    )


@router.get("/panorama")
def panorama_de_inventario(
    sesion: SesionBD, usuario: PuedeVer, sede_id: uuid.UUID
) -> PanoramaInventario:
    return panorama.panorama(sesion, sede_id, _ve_costos(usuario))


@router.get("/productos/{variante_id}")
def ficha_de_inventario(
    variante_id: uuid.UUID, sesion: SesionBD, usuario: PuedeVer, sede_id: uuid.UUID
) -> FichaInventario:
    """Lotes PEPS, últimos movimientos y ventas de una variante en la sede."""
    return panorama.ficha(sesion, variante_id, sede_id, _ve_costos(usuario))


@router.get("/kardex/{variante_id}")
def obtener_kardex(
    variante_id: uuid.UUID,
    sesion: SesionBD,
    usuario: PuedeVer,
    sede_id: uuid.UUID,
    limite: Annotated[int, Query(ge=1, le=500)] = 100,
) -> Kardex:
    return servicio.obtener_kardex(sesion, variante_id, sede_id, _ve_costos(usuario), limite)


PuedeAjustar = Annotated[UsuarioActual, Depends(requiere_permiso("inventario.ajustar"))]


@router.post("/ajustes", status_code=status.HTTP_201_CREATED)
def registrar_ajuste(datos: AjusteCrear, sesion: SesionBD, actor: PuedeAjustar) -> AjusteSalida:
    return ajustes.registrar_ajuste(sesion, datos, actor)
