"""Datos y parámetros de la empresa (RF-001 y RF-002). Hay una sola fila por instalación."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from everest_api.core.errores import NoEncontrado
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.configuracion.esquemas import EmpresaActualizar
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.nucleo.modelos import Empresa

_OBLIGATORIOS = {"nombre", "meta_ventas_mensual", "margen_objetivo_pct", "descuento_maximo_pct"}


def obtener_empresa(sesion: Session) -> Empresa:
    empresa = sesion.scalars(select(Empresa).limit(1)).one_or_none()
    if empresa is None:
        raise NoEncontrado("La empresa no está configurada: ejecuta la carga inicial")
    return empresa


def actualizar_empresa(sesion: Session, datos: EmpresaActualizar, actor: UsuarioActual) -> Empresa:
    empresa = obtener_empresa(sesion)
    cambios = datos.model_dump(exclude_unset=True)
    antes = {campo: str(getattr(empresa, campo)) for campo in cambios}
    for campo, valor in cambios.items():
        if valor is None and campo in _OBLIGATORIOS:
            continue
        setattr(empresa, campo, valor)
    auditoria.registrar(
        sesion,
        entidad="Empresa",
        entidad_id=empresa.id,
        accion="ACTUALIZAR",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        antes=antes,
        despues=datos.model_dump(mode="json", exclude_unset=True),
    )
    sesion.commit()
    return empresa
