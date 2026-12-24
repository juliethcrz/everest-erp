import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from everest_api.core.esquemas import Pagina
from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.cartera import panorama, servicio
from everest_api.modulos.cartera.esquemas import (
    AbonoCrear,
    DeudorSalida,
    Eliminacion,
    EstadoCuentaCliente,
    EstadoDeudor,
    PaginaDeudores,
    PanoramaCartera,
    ReciboResumen,
    ReciboSalida,
    ResumenCartera,
)
from everest_api.modulos.ventas.rutas import ClaveIdempotencia

router = APIRouter(prefix="/api/cartera", tags=["cartera"])

PuedeVer = Annotated[UsuarioActual, Depends(requiere_permiso("cartera.ver"))]
PuedeAbonar = Annotated[UsuarioActual, Depends(requiere_permiso("cartera.abonar"))]


@router.get("/resumen")
def resumen(sesion: SesionBD, _: PuedeVer) -> ResumenCartera:
    return servicio.resumen(sesion)


@router.get("/panorama")
def panorama_de_cartera(sesion: SesionBD, _: PuedeVer) -> PanoramaCartera:
    return panorama.panorama(sesion)


@router.get("/clientes")
def clientes_con_deuda(
    sesion: SesionBD,
    _: PuedeVer,
    buscar: Annotated[str | None, Query(max_length=60)] = None,
    filtro: EstadoDeudor | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 25,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
) -> PaginaDeudores:
    """Quién debe, en qué estado (en mora, por vencer, al día) y cuándo abonó por última vez."""
    return panorama.listar(sesion, buscar, filtro, limite, desplazamiento)


@router.get("/deudores")
def listar_deudores(
    sesion: SesionBD,
    _: PuedeVer,
    buscar: Annotated[str | None, Query(max_length=60)] = None,
    solo_en_mora: bool = False,
    limite: Annotated[int, Query(ge=1, le=100)] = 25,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[DeudorSalida]:
    deudores, total = servicio.listar_deudores(sesion, buscar, solo_en_mora, limite, desplazamiento)
    return Pagina(elementos=deudores, total=total)


@router.get("/clientes/{cliente_id}")
def estado_de_cuenta(cliente_id: uuid.UUID, sesion: SesionBD, _: PuedeVer) -> EstadoCuentaCliente:
    return servicio.estado_de_cuenta(sesion, cliente_id)


@router.post("/abonos", status_code=status.HTTP_201_CREATED)
def registrar_abono(
    datos: AbonoCrear,
    clave: ClaveIdempotencia,
    sesion: SesionBD,
    actor: PuedeAbonar,
    respuesta: Response,
) -> ReciboSalida:
    recibo, es_nuevo = servicio.registrar_abono(sesion, datos, clave, actor)
    if not es_nuevo:
        respuesta.status_code = status.HTTP_200_OK
    return recibo


@router.get("/recibos/{recibo_id}")
def obtener_recibo(recibo_id: uuid.UUID, sesion: SesionBD, _: PuedeVer) -> ReciboSalida:
    return servicio.obtener_recibo(sesion, recibo_id)


PuedeEliminar = Annotated[UsuarioActual, Depends(requiere_permiso("cartera.eliminar_abono"))]


@router.get("/recibos")
def listar_recibos(
    sesion: SesionBD,
    _: PuedeVer,
    cliente_id: uuid.UUID | None = None,
    incluir_eliminados: bool = False,
    limite: Annotated[int, Query(ge=1, le=100)] = 25,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[ReciboResumen]:
    recibos, total = servicio.listar_recibos(
        sesion, cliente_id, incluir_eliminados, limite, desplazamiento
    )
    return Pagina(elementos=recibos, total=total)


@router.post("/recibos/{recibo_id}/eliminar")
def eliminar_recibo(
    recibo_id: uuid.UUID, datos: Eliminacion, sesion: SesionBD, actor: PuedeEliminar
) -> ReciboSalida:
    return servicio.eliminar_recibo(sesion, recibo_id, datos.motivo, actor)


@router.post("/recibos/{recibo_id}/restaurar")
def restaurar_recibo(recibo_id: uuid.UUID, sesion: SesionBD, actor: PuedeEliminar) -> ReciboSalida:
    return servicio.restaurar_recibo(sesion, recibo_id, actor)
