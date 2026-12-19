import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Response, status

from everest_api.core.esquemas import Pagina
from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.ventas import devoluciones, servicio
from everest_api.modulos.ventas.esquemas import (
    DevolucionVentaCrear,
    DevolucionVentaSalida,
    Reintegro,
    VentaCrear,
    VentaResumen,
    VentaSalida,
)
from everest_api.modulos.ventas.modelos import EstadoVenta, MedioPago

router = APIRouter(prefix="/api/ventas", tags=["ventas"])

PuedeVender = Annotated[UsuarioActual, Depends(requiere_permiso("ventas.crear"))]
PuedeVer = Annotated[UsuarioActual, Depends(requiere_permiso("ventas.ver"))]
# La pantalla genera un UUID por intento de venta y lo repite si reintenta
ClaveIdempotencia = Annotated[
    str, Header(alias="Idempotency-Key", min_length=16, max_length=64, pattern=r"^[\w-]+$")
]


def _ve_costos(usuario: UsuarioActual) -> bool:
    return "costos.ver" in usuario.permisos


@router.post("", status_code=status.HTTP_201_CREATED)
def registrar_venta(
    datos: VentaCrear,
    clave: ClaveIdempotencia,
    sesion: SesionBD,
    actor: PuedeVender,
    respuesta: Response,
) -> VentaSalida:
    venta, es_nueva = servicio.registrar_venta(sesion, datos, clave, actor)
    if not es_nueva:
        # Un reintento no crea nada: responde 200 con la venta que ya existía
        respuesta.status_code = status.HTTP_200_OK
    return servicio.describir(venta, _ve_costos(actor))


@router.get("")
def listar_ventas(
    sesion: SesionBD,
    _: PuedeVer,
    sede_id: uuid.UUID | None = None,
    cliente_id: uuid.UUID | None = None,
    desde: date | None = None,
    hasta: date | None = None,
    estado: EstadoVenta | None = None,
    medio_pago: MedioPago | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 25,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[VentaResumen]:
    ventas, total = servicio.listar_ventas(
        sesion, sede_id, cliente_id, desde, hasta, estado, medio_pago, limite, desplazamiento
    )
    return Pagina(
        elementos=[servicio.resumir(v) for v in ventas],
        total=total,
    )


@router.get("/{venta_id}")
def obtener_venta(venta_id: uuid.UUID, sesion: SesionBD, usuario: PuedeVer) -> VentaSalida:
    return servicio.describir(servicio.obtener_venta(sesion, venta_id), _ve_costos(usuario))


PuedeAnular = Annotated[UsuarioActual, Depends(requiere_permiso("ventas.anular"))]


@router.get("/{venta_id}/devoluciones")
def listar_devoluciones(
    venta_id: uuid.UUID, sesion: SesionBD, _: PuedeVer
) -> list[DevolucionVentaSalida]:
    return [DevolucionVentaSalida.model_validate(d) for d in devoluciones.listar(sesion, venta_id)]


@router.post("/{venta_id}/devoluciones", status_code=status.HTTP_201_CREATED)
def devolver(
    venta_id: uuid.UUID, datos: DevolucionVentaCrear, sesion: SesionBD, actor: PuedeAnular
) -> DevolucionVentaSalida:
    return DevolucionVentaSalida.model_validate(
        devoluciones.devolver(sesion, venta_id, datos, actor)
    )


@router.post("/{venta_id}/anular")
def anular(
    venta_id: uuid.UUID, datos: Reintegro, sesion: SesionBD, actor: PuedeAnular
) -> DevolucionVentaSalida:
    return DevolucionVentaSalida.model_validate(devoluciones.anular(sesion, venta_id, datos, actor))
