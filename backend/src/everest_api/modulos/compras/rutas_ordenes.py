"""Órdenes de compra, sugerencias y resumen. Van en su propio router, registrado antes que
el de recepciones, para que `/api/compras/ordenes` no se confunda con `/api/compras/{id}`."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from everest_api.core.esquemas import Pagina
from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.compras import ordenes, servicio, sugerencias
from everest_api.modulos.compras.esquemas import (
    CompraSalida,
    Motivo,
    OrdenCrear,
    OrdenSalida,
    RecepcionCrear,
    ResumenCompras,
    Sugerencia,
)
from everest_api.modulos.compras.modelos import EstadoOrden

router = APIRouter(prefix="/api/compras", tags=["compras"])

PuedeComprar = Annotated[UsuarioActual, Depends(requiere_permiso("compras.registrar"))]


@router.get("/resumen")
def resumen(sesion: SesionBD, _: PuedeComprar) -> ResumenCompras:
    return servicio.resumen(sesion)


@router.get("/sugerencias")
def sugerencias_de_compra(
    sede_id: uuid.UUID, sesion: SesionBD, _: PuedeComprar
) -> list[Sugerencia]:
    return sugerencias.sugerir(sesion, sede_id)


@router.get("/ordenes")
def listar_ordenes(
    sesion: SesionBD,
    _: PuedeComprar,
    estado: EstadoOrden | None = None,
    solo_abiertas: bool = False,
    proveedor_id: uuid.UUID | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 25,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[OrdenSalida]:
    lista, total = ordenes.listar_ordenes(
        sesion, estado, solo_abiertas, proveedor_id, limite, desplazamiento
    )
    return Pagina(elementos=[ordenes.describir(o) for o in lista], total=total)


@router.post("/ordenes", status_code=status.HTTP_201_CREATED)
def crear_orden(datos: OrdenCrear, sesion: SesionBD, actor: PuedeComprar) -> OrdenSalida:
    return ordenes.describir(ordenes.crear_orden(sesion, datos, actor))


@router.get("/ordenes/{orden_id}")
def obtener_orden(orden_id: uuid.UUID, sesion: SesionBD, _: PuedeComprar) -> OrdenSalida:
    return ordenes.describir(ordenes.obtener_orden(sesion, orden_id))


@router.post("/ordenes/{orden_id}/recepciones", status_code=status.HTTP_201_CREATED)
def registrar_llegada(
    orden_id: uuid.UUID, datos: RecepcionCrear, sesion: SesionBD, actor: PuedeComprar
) -> CompraSalida:
    return servicio.describir(ordenes.recibir(sesion, orden_id, datos, actor))


@router.post("/ordenes/{orden_id}/cerrar")
def cerrar_orden(
    orden_id: uuid.UUID, datos: Motivo, sesion: SesionBD, actor: PuedeComprar
) -> OrdenSalida:
    return ordenes.describir(ordenes.cerrar(sesion, orden_id, datos.motivo, actor))


@router.post("/ordenes/{orden_id}/cancelar")
def cancelar_orden(
    orden_id: uuid.UUID, datos: Motivo, sesion: SesionBD, actor: PuedeComprar
) -> OrdenSalida:
    return ordenes.describir(ordenes.cancelar(sesion, orden_id, datos.motivo, actor))
