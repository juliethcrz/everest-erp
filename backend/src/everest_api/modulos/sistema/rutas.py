from typing import Annotated

from fastapi import APIRouter, Depends, Request

from everest_api.core.red import ip_del_cliente
from everest_api.modulos.adjuntos.esquemas import AdjuntoSalida
from everest_api.modulos.auth.dependencias import SesionBD, UsuarioHabilitado, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.sistema import modulos, reinicio
from everest_api.modulos.sistema.esquemas import (
    ModuloCambio,
    ModuloSalida,
    Reinicio,
    ReinicioSalida,
)
from everest_api.modulos.sistema.modelos import DESCRIPCION_MODULOS, CodigoModulo

router = APIRouter(prefix="/api/sistema", tags=["sistema"])

PuedeGestionarModulos = Annotated[UsuarioActual, Depends(requiere_permiso("modulos.gestionar"))]
PuedeReiniciar = Annotated[UsuarioActual, Depends(requiere_permiso("sistema.reiniciar"))]


def _salida(codigo: CodigoModulo, activo: bool) -> ModuloSalida:
    nombre, descripcion = DESCRIPCION_MODULOS[codigo]
    return ModuloSalida(codigo=codigo, nombre=nombre, descripcion=descripcion, activo=activo)


@router.get("/modulos")
def listar_modulos(sesion: SesionBD, _: UsuarioHabilitado) -> list[ModuloSalida]:
    # Todos lo leen: el menú del frontend se arma con esto
    return [_salida(c, activo) for c, activo in modulos.estados(sesion).items()]


@router.put("/modulos/{codigo}")
def cambiar_modulo(
    codigo: CodigoModulo, datos: ModuloCambio, sesion: SesionBD, actor: PuedeGestionarModulos
) -> ModuloSalida:
    return _salida(codigo, modulos.cambiar(sesion, codigo, datos.activo, actor))


@router.post("/reiniciar")
def reiniciar(
    datos: Reinicio, sesion: SesionBD, actor: PuedeReiniciar, request: Request
) -> ReinicioSalida:
    ip = ip_del_cliente(request)
    resultado = reinicio.reiniciar(
        sesion, actor, datos.confirmacion, datos.contrasena, datos.conservar_maestros, ip
    )
    return ReinicioSalida(
        respaldo=AdjuntoSalida.model_validate(resultado.respaldo),
        borrados=resultado.borrados,
    )


@router.get("/respaldos")
def listar_respaldos(sesion: SesionBD, _: PuedeReiniciar) -> list[AdjuntoSalida]:
    # Se descargan con GET /api/adjuntos/{id}/archivo, que vuelve a pedir el permiso
    return [AdjuntoSalida.model_validate(r) for r in reinicio.respaldos(sesion)]
