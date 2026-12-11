import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from everest_api.core.esquemas import Pagina
from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.terceros import servicio
from everest_api.modulos.terceros.esquemas import (
    ProveedorActualizar,
    ProveedorCrear,
    ProveedorSalida,
)

router = APIRouter(prefix="/api/proveedores", tags=["proveedores"])

PuedeVer = Annotated[UsuarioActual, Depends(requiere_permiso("terceros.ver"))]
PuedeGestionar = Annotated[UsuarioActual, Depends(requiere_permiso("terceros.gestionar"))]


@router.get("")
def listar_proveedores(
    sesion: SesionBD,
    _: PuedeVer,
    buscar: Annotated[str | None, Query(max_length=60)] = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 25,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[ProveedorSalida]:
    proveedores, total = servicio.listar_proveedores(sesion, buscar, limite, desplazamiento)
    return Pagina(elementos=[ProveedorSalida.model_validate(p) for p in proveedores], total=total)


@router.post("", status_code=status.HTTP_201_CREATED)
def crear_proveedor(
    datos: ProveedorCrear, sesion: SesionBD, actor: PuedeGestionar
) -> ProveedorSalida:
    return ProveedorSalida.model_validate(servicio.crear_proveedor(sesion, datos, actor))


@router.get("/{proveedor_id}")
def obtener_proveedor(proveedor_id: uuid.UUID, sesion: SesionBD, _: PuedeVer) -> ProveedorSalida:
    return ProveedorSalida.model_validate(servicio.obtener_proveedor(sesion, proveedor_id))


@router.patch("/{proveedor_id}")
def actualizar_proveedor(
    proveedor_id: uuid.UUID, datos: ProveedorActualizar, sesion: SesionBD, actor: PuedeGestionar
) -> ProveedorSalida:
    proveedor = servicio.actualizar_proveedor(sesion, proveedor_id, datos, actor)
    return ProveedorSalida.model_validate(proveedor)
