import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status

from everest_api.core.esquemas import Pagina
from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.compras.esquemas import Motivo
from everest_api.modulos.gastos import servicio
from everest_api.modulos.gastos.esquemas import (
    CategoriaGastoCrear,
    CategoriaGastoSalida,
    GastoCrear,
    GastoFijoActualizar,
    GastoFijoCrear,
    GastoFijoSalida,
    GastoSalida,
    MesHistorico,
    PresupuestoMes,
    ResumenGastos,
)

router = APIRouter(prefix="/api/gastos", tags=["gastos"])

# Los gastos muestran lo que cuesta sostener el negocio: no son para el perfil vendedor
PuedeVer = Annotated[UsuarioActual, Depends(requiere_permiso("gastos.ver"))]
PuedeRegistrar = Annotated[UsuarioActual, Depends(requiere_permiso("gastos.registrar"))]
PATRON_MES = r"^\d{4}-(0[1-9]|1[0-2])$"
MesConsulta = Annotated[str | None, Query(pattern=PATRON_MES)]
MesRuta = Annotated[str, Path(pattern=PATRON_MES)]


@router.get("/categorias")
def listar_categorias(sesion: SesionBD, _: PuedeVer) -> list[CategoriaGastoSalida]:
    return [CategoriaGastoSalida.model_validate(c) for c in servicio.listar_categorias(sesion)]


@router.post("/categorias", status_code=status.HTTP_201_CREATED)
def crear_categoria(
    datos: CategoriaGastoCrear, sesion: SesionBD, _: PuedeRegistrar
) -> CategoriaGastoSalida:
    return CategoriaGastoSalida.model_validate(servicio.crear_categoria(sesion, datos))


@router.get("/resumen")
def resumen(sesion: SesionBD, _: PuedeVer, mes: MesConsulta = None) -> ResumenGastos:
    return servicio.resumen(sesion, mes or servicio.mes_actual())


@router.get("/historico")
def historico(
    sesion: SesionBD, _: PuedeVer, anio: Annotated[int, Query(ge=2020, le=2100)]
) -> list[MesHistorico]:
    return servicio.historico(sesion, anio)


@router.get("/fijos")
def fijos(sesion: SesionBD, _: PuedeVer, mes: MesConsulta = None) -> list[GastoFijoSalida]:
    return servicio.fijos_del_mes(sesion, mes or servicio.mes_actual())


@router.post("/fijos", status_code=status.HTTP_201_CREATED)
def crear_fijo(datos: GastoFijoCrear, sesion: SesionBD, actor: PuedeRegistrar) -> GastoFijoSalida:
    fijo = servicio.crear_fijo(sesion, datos, actor)
    return next(f for f in servicio.fijos_del_mes(sesion, servicio.mes_actual()) if f.id == fijo.id)


@router.patch("/fijos/{fijo_id}")
def actualizar_fijo(
    fijo_id: uuid.UUID, datos: GastoFijoActualizar, sesion: SesionBD, _: PuedeRegistrar
) -> GastoFijoSalida:
    servicio.actualizar_fijo(sesion, fijo_id, datos)
    return next(f for f in servicio.fijos_del_mes(sesion, servicio.mes_actual()) if f.id == fijo_id)


@router.put("/presupuestos/{mes}", status_code=status.HTTP_204_NO_CONTENT)
def guardar_presupuesto(
    mes: MesRuta, datos: PresupuestoMes, sesion: SesionBD, actor: PuedeRegistrar
) -> None:
    servicio.guardar_presupuesto(sesion, mes, datos, actor)


@router.post("/presupuestos/{mes}/copiar-anterior", status_code=status.HTTP_204_NO_CONTENT)
def copiar_presupuesto(mes: MesRuta, sesion: SesionBD, actor: PuedeRegistrar) -> None:
    servicio.copiar_presupuesto(sesion, mes, actor)


@router.get("")
def listar_gastos(
    sesion: SesionBD,
    _: PuedeVer,
    mes: MesConsulta = None,
    categoria_id: uuid.UUID | None = None,
    solo_fijos: bool | None = None,
    buscar: Annotated[str | None, Query(max_length=60)] = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 25,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[GastoSalida]:
    gastos, total = servicio.listar(
        sesion,
        mes or servicio.mes_actual(),
        categoria_id,
        solo_fijos,
        buscar,
        limite,
        desplazamiento,
    )
    return Pagina(elementos=[servicio.describir(g) for g in gastos], total=total)


@router.post("", status_code=status.HTTP_201_CREATED)
def registrar_gasto(datos: GastoCrear, sesion: SesionBD, actor: PuedeRegistrar) -> GastoSalida:
    return servicio.describir(servicio.registrar(sesion, datos, actor))


@router.post("/{gasto_id}/anular")
def anular_gasto(
    gasto_id: uuid.UUID, datos: Motivo, sesion: SesionBD, actor: PuedeRegistrar
) -> GastoSalida:
    return servicio.describir(servicio.anular(sesion, gasto_id, datos.motivo, actor))
