import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Response, status

from everest_api.core.esquemas import Pagina
from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.ventas import cotizacion, devoluciones, lista, panorama, servicio
from everest_api.modulos.ventas.esquemas import (
    Cotizacion,
    CotizacionPedido,
    DevolucionVentaCrear,
    DevolucionVentaSalida,
    PanoramaVentas,
    ProductoParaVender,
    Reintegro,
    SituacionVenta,
    VentaCrear,
    VentaResumen,
    VentaSalida,
)
from everest_api.modulos.ventas.modelos import MedioPago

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


@router.get("/productos")
def productos_para_vender(
    sede_id: uuid.UUID,
    sesion: SesionBD,
    _: PuedeVender,
    buscar: Annotated[str, Query(min_length=1, max_length=60)],
    limite: Annotated[int, Query(ge=1, le=20)] = 8,
) -> list[ProductoParaVender]:
    """El buscador de la nueva venta: precio de catálogo y unidades en la sede."""
    return cotizacion.buscar_productos(sesion, sede_id, buscar, limite)


@router.post("/cotizacion")
def cotizar(pedido: CotizacionPedido, sesion: SesionBD, actor: PuedeVender) -> Cotizacion:
    """Totales, stock y ganancia de una venta en preparación. No registra nada."""
    return cotizacion.cotizar(sesion, pedido, actor)


@router.get("")
def listar_ventas(
    sesion: SesionBD,
    usuario: PuedeVer,
    sede_id: uuid.UUID | None = None,
    cliente_id: uuid.UUID | None = None,
    desde: date | None = None,
    hasta: date | None = None,
    situacion: SituacionVenta | None = None,
    medio_pago: MedioPago | None = None,
    buscar: Annotated[
        str | None, Query(max_length=60, description="Cliente, número o producto")
    ] = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 25,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[VentaResumen]:
    condiciones = lista.filtros(desde, hasta, cliente_id, sede_id, medio_pago, buscar)
    filas, total = lista.listar(sesion, condiciones, situacion, limite, desplazamiento)
    ver_costos = _ve_costos(usuario)
    return Pagina(elementos=[lista.resumir(v, c, ver_costos) for v, c in filas], total=total)


@router.get("/panorama")
def panorama_de_ventas(
    sesion: SesionBD,
    usuario: PuedeVer,
    desde: date | None = None,
    hasta: date | None = None,
    medio_pago: MedioPago | None = None,
    buscar: Annotated[str | None, Query(max_length=60)] = None,
) -> PanoramaVentas:
    """Indicadores, conteo de cada pestaña y los bloques de abajo de la pantalla 2."""
    return panorama.calcular(sesion, desde, hasta, medio_pago, buscar, _ve_costos(usuario))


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
