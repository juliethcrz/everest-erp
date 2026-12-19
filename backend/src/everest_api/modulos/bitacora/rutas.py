"""Bitácora (RF-066) y reversión (RF-067)."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from everest_api.core.esquemas import Pagina
from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.bitacora import servicio
from everest_api.modulos.bitacora.esquemas import (
    FiltrosBitacora,
    RegistroBitacora,
    RevertidoSalida,
    RevertirPedido,
)

router = APIRouter(prefix="/api/bitacora", tags=["bitácora"])

PuedeVer = Annotated[UsuarioActual, Depends(requiere_permiso("bitacora.ver"))]


@router.get("")
def listar(
    sesion: SesionBD,
    actor: PuedeVer,
    usuario: str | None = None,
    entidad: str | None = None,
    accion: str | None = None,
    entidad_id: str | None = None,
    desde: date | None = None,
    hasta: date | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 25,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[RegistroBitacora]:
    registros, total = servicio.listar(
        sesion, actor, usuario, entidad, accion, desde, hasta, entidad_id, limite, desplazamiento
    )
    return Pagina(elementos=registros, total=total)


@router.get("/filtros")
def filtros(sesion: SesionBD, _: PuedeVer) -> FiltrosBitacora:
    return servicio.filtros(sesion)


@router.post("/{registro_id}/revertir")
def revertir(
    registro_id: int, pedido: RevertirPedido, sesion: SesionBD, actor: PuedeVer
) -> RevertidoSalida:
    # Además de ver la bitácora, el servicio exige el permiso de la anulación original
    return servicio.revertir(sesion, registro_id, pedido, actor)
