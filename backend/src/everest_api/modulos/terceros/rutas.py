import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from everest_api.core.esquemas import Pagina
from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.terceros import servicio
from everest_api.modulos.terceros.esquemas import (
    NotaCrear,
    NotaSalida,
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
    return Pagina(elementos=[servicio.describir_proveedor(p) for p in proveedores], total=total)


@router.post("", status_code=status.HTTP_201_CREATED)
def crear_proveedor(
    datos: ProveedorCrear, sesion: SesionBD, actor: PuedeGestionar
) -> ProveedorSalida:
    return servicio.describir_proveedor(servicio.crear_proveedor(sesion, datos, actor))


@router.get("/{proveedor_id}")
def obtener_proveedor(proveedor_id: uuid.UUID, sesion: SesionBD, _: PuedeVer) -> ProveedorSalida:
    return servicio.describir_proveedor(servicio.obtener_proveedor(sesion, proveedor_id))


@router.patch("/{proveedor_id}")
def actualizar_proveedor(
    proveedor_id: uuid.UUID, datos: ProveedorActualizar, sesion: SesionBD, actor: PuedeGestionar
) -> ProveedorSalida:
    proveedor = servicio.actualizar_proveedor(sesion, proveedor_id, datos, actor)
    return servicio.describir_proveedor(proveedor)


@router.get("/{proveedor_id}/notas")
def listar_notas(proveedor_id: uuid.UUID, sesion: SesionBD, _: PuedeVer) -> list[NotaSalida]:
    proveedor = servicio.obtener_proveedor(sesion, proveedor_id)
    return [NotaSalida.model_validate(n) for n in servicio.listar_notas(sesion, proveedor)]


@router.post("/{proveedor_id}/notas", status_code=status.HTTP_201_CREATED)
def agregar_nota(
    proveedor_id: uuid.UUID, datos: NotaCrear, sesion: SesionBD, actor: PuedeGestionar
) -> NotaSalida:
    proveedor = servicio.obtener_proveedor(sesion, proveedor_id)
    return NotaSalida.model_validate(servicio.agregar_nota(sesion, proveedor, datos, actor))
