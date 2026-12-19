"""Activar y desactivar módulos (RF-004)."""

from collections.abc import Callable

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from everest_api.modulos.auth.dependencias import SesionBD
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.sistema.modelos import DESCRIPCION_MODULOS, CodigoModulo, Modulo


def esta_activo(sesion: Session, codigo: CodigoModulo) -> bool:
    activo = sesion.scalar(select(Modulo.activo).where(Modulo.codigo == codigo.value))
    return activo is not False


def estados(sesion: Session) -> dict[CodigoModulo, bool]:
    guardados = {
        codigo: activo for codigo, activo in sesion.execute(select(Modulo.codigo, Modulo.activo))
    }
    return {codigo: guardados.get(codigo.value, True) for codigo in CodigoModulo}


def cambiar(sesion: Session, codigo: CodigoModulo, activo: bool, actor: UsuarioActual) -> bool:
    modulo = sesion.get(Modulo, codigo.value, with_for_update=True)
    if modulo is None:
        modulo = Modulo(codigo=codigo.value, activo=True)
        sesion.add(modulo)
    antes = modulo.activo
    if antes != activo:
        modulo.activo = activo
        modulo.actualizado_por = actor.id
        auditoria.registrar(
            sesion,
            entidad="Modulo",
            entidad_id=codigo.value,
            accion="ACTIVAR" if activo else "DESACTIVAR",
            usuario_id=actor.id,
            usuario_correo=actor.correo,
            antes={"activo": antes},
            despues={"activo": activo},
        )
    sesion.commit()
    return activo


def requiere_modulo(codigo: CodigoModulo) -> Callable[[Session], None]:
    """Dependencia para un router entero: si el módulo está apagado, nada de él responde."""

    def verificar(sesion: SesionBD) -> None:
        if not esta_activo(sesion, codigo):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"El módulo {DESCRIPCION_MODULOS[codigo][0]} está desactivado",
            )

    return verificar
