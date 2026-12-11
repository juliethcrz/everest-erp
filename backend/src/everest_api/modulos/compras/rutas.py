import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from everest_api.core.esquemas import Pagina
from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.compras import servicio
from everest_api.modulos.compras.esquemas import (
    Anulacion,
    CompraCrear,
    CompraResumen,
    CompraSalida,
    DevolucionCrear,
    DevolucionSalida,
    MovimientoSaldoSalida,
    SaldoProveedor,
)

router = APIRouter(prefix="/api/compras", tags=["compras"])
router_saldos = APIRouter(prefix="/api/proveedores", tags=["proveedores"])

# Una compra muestra costos, así que verlas exige el mismo permiso que registrarlas
PuedeRegistrar = Annotated[UsuarioActual, Depends(requiere_permiso("compras.registrar"))]
PuedeAnular = Annotated[UsuarioActual, Depends(requiere_permiso("compras.anular"))]


@router.get("")
def listar_compras(
    sesion: SesionBD,
    _: PuedeRegistrar,
    proveedor_id: uuid.UUID | None = None,
    desde: date | None = None,
    hasta: date | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 25,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[CompraResumen]:
    compras, total = servicio.listar_compras(
        sesion, proveedor_id, desde, hasta, limite, desplazamiento
    )
    return Pagina(elementos=[CompraResumen.model_validate(c) for c in compras], total=total)


@router.post("", status_code=status.HTTP_201_CREATED)
def registrar_compra(datos: CompraCrear, sesion: SesionBD, actor: PuedeRegistrar) -> CompraSalida:
    return servicio.describir(servicio.registrar_compra(sesion, datos, actor))


@router.get("/{compra_id}")
def obtener_compra(compra_id: uuid.UUID, sesion: SesionBD, _: PuedeRegistrar) -> CompraSalida:
    return servicio.describir(servicio.obtener_compra(sesion, compra_id))


@router.post("/{compra_id}/anular")
def anular_compra(
    compra_id: uuid.UUID, datos: Anulacion, sesion: SesionBD, actor: PuedeAnular
) -> CompraSalida:
    return servicio.describir(servicio.anular_compra(sesion, compra_id, datos, actor))


@router.get("/{compra_id}/devoluciones")
def listar_devoluciones(
    compra_id: uuid.UUID, sesion: SesionBD, _: PuedeRegistrar
) -> list[DevolucionSalida]:
    devoluciones = servicio.listar_devoluciones(sesion, compra_id)
    return [DevolucionSalida.model_validate(d) for d in devoluciones]


# Devolver mercancía saca inventario y genera saldo: exige el mismo permiso que anular
@router.post("/{compra_id}/devoluciones", status_code=status.HTTP_201_CREATED)
def registrar_devolucion(
    compra_id: uuid.UUID, datos: DevolucionCrear, sesion: SesionBD, actor: PuedeAnular
) -> DevolucionSalida:
    devolucion = servicio.registrar_devolucion(sesion, compra_id, datos, actor)
    return DevolucionSalida.model_validate(devolucion)


@router_saldos.get("/{proveedor_id}/saldo")
def consultar_saldo(proveedor_id: uuid.UUID, sesion: SesionBD, _: PuedeRegistrar) -> SaldoProveedor:
    return SaldoProveedor(
        proveedor_id=proveedor_id,
        saldo=servicio.saldo_a_favor(sesion, proveedor_id),
        movimientos=[
            MovimientoSaldoSalida.model_validate(m)
            for m in servicio.movimientos_saldo(sesion, proveedor_id)
        ],
    )
