from sqlalchemy import select
from sqlalchemy.orm import Session

from everest_api.core.busqueda import contiene
from everest_api.core.errores import ErrorDeNegocio
from everest_api.modulos.territorio.esquemas import Ubicacion
from everest_api.modulos.territorio.modelos import Departamento, Municipio


def listar_departamentos(sesion: Session) -> list[Departamento]:
    return list(sesion.scalars(select(Departamento).order_by(Departamento.nombre)))


def listar_municipios(
    sesion: Session, departamento: str | None, buscar: str | None, limite: int
) -> list[Municipio]:
    consulta = select(Municipio)
    if departamento:
        consulta = consulta.where(Municipio.departamento_codigo == departamento)
    if buscar:
        consulta = consulta.where(contiene(Municipio.nombre, buscar))
    return list(sesion.scalars(consulta.order_by(Municipio.nombre).limit(limite)))


def validar_municipio(sesion: Session, codigo: str | None) -> None:
    if codigo is not None and sesion.get(Municipio, codigo) is None:
        raise ErrorDeNegocio("El municipio no existe en el catálogo del DANE")


def ubicacion(municipio: Municipio | None) -> Ubicacion | None:
    if municipio is None:
        return None
    return Ubicacion(
        municipio_codigo=municipio.codigo,
        municipio=municipio.nombre,
        departamento_codigo=municipio.departamento_codigo,
        departamento=municipio.departamento.nombre,
    )
