from typing import Annotated

from fastapi import APIRouter, Query

from everest_api.modulos.auth.dependencias import SesionBD, UsuarioAutenticado
from everest_api.modulos.territorio import servicio
from everest_api.modulos.territorio.esquemas import DepartamentoSalida, MunicipioSalida

router = APIRouter(prefix="/api/territorio", tags=["territorio"])


@router.get("/departamentos")
def listar_departamentos(sesion: SesionBD, _: UsuarioAutenticado) -> list[DepartamentoSalida]:
    return [DepartamentoSalida.model_validate(d) for d in servicio.listar_departamentos(sesion)]


@router.get("/municipios")
def listar_municipios(
    sesion: SesionBD,
    _: UsuarioAutenticado,
    departamento: Annotated[str | None, Query(pattern=r"^\d{2}$")] = None,
    buscar: Annotated[str | None, Query(max_length=60)] = None,
    limite: Annotated[int, Query(ge=1, le=1200)] = 200,
) -> list[MunicipioSalida]:
    municipios = servicio.listar_municipios(sesion, departamento, buscar, limite)
    return [MunicipioSalida.model_validate(m) for m in municipios]
