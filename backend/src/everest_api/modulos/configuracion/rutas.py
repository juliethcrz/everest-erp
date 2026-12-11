from typing import Annotated

from fastapi import APIRouter, Depends

from everest_api.modulos.auth.dependencias import SesionBD, UsuarioAutenticado, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.configuracion import servicio
from everest_api.modulos.configuracion.esquemas import EmpresaActualizar, EmpresaSalida

router = APIRouter(prefix="/api/configuracion", tags=["configuración"])

PuedeGestionar = Annotated[UsuarioActual, Depends(requiere_permiso("configuracion.gestionar"))]


@router.get("")
def obtener(sesion: SesionBD, _: UsuarioAutenticado) -> EmpresaSalida:
    # Todos la leen: el tablero y el formulario de venta usan la meta y el tope de descuento
    return EmpresaSalida.model_validate(servicio.obtener_empresa(sesion))


@router.patch("")
def actualizar(datos: EmpresaActualizar, sesion: SesionBD, actor: PuedeGestionar) -> EmpresaSalida:
    return EmpresaSalida.model_validate(servicio.actualizar_empresa(sesion, datos, actor))
