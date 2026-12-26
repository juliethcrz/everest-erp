import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from everest_api.core.esquemas import Pagina
from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.compras import pagar, servicio
from everest_api.modulos.compras.esquemas import (
    Anulacion,
    CompraCrear,
    CompraResumen,
    CompraSalida,
    ComprasDeProveedor,
    CuentaPorPagarDetalle,
    CuentaPorPagarSalida,
    DevolucionCrear,
    DevolucionSalida,
    MovimientoSaldoSalida,
    PagoProveedorCrear,
    ResumenPorPagar,
    SaldoProveedor,
    UltimoCosto,
)
from everest_api.modulos.compras.modelos import EstadoCuentaPorPagar
from everest_api.modulos.ventas.rutas import ClaveIdempotencia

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


@router.get("/por-proveedor")
def compras_por_proveedor(sesion: SesionBD, _: PuedeRegistrar) -> list[ComprasDeProveedor]:
    """Lo comprado, lo que se debe y el flete de cada proveedor (pantalla de Proveedores)."""
    return servicio.por_proveedor(sesion)


@router.get("/ultimos-costos")
def ultimos_costos(
    sesion: SesionBD,
    _: PuedeRegistrar,
    proveedor_id: uuid.UUID,
    variante_id: Annotated[list[uuid.UUID], Query(max_length=100)],
) -> list[UltimoCosto]:
    """Lo último que se le pagó al proveedor por cada producto: llena el costo al registrar."""
    return servicio.ultimos_costos(sesion, proveedor_id, variante_id)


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


# --- Cuentas por pagar (RF-081) ---------------------------------------------------

# Router propio, registrado antes que el de compras: si no, «/api/compras/{compra_id}»
# tomaría «cuentas-por-pagar» como si fuera el id de una compra
router_por_pagar = APIRouter(prefix="/api/compras", tags=["cuentas por pagar"])
PuedePagar = Annotated[UsuarioActual, Depends(requiere_permiso("compras.pagar"))]


@router_por_pagar.get("/cuentas-por-pagar")
def listar_por_pagar(
    sesion: SesionBD,
    _: PuedePagar,
    estado: EstadoCuentaPorPagar | None = EstadoCuentaPorPagar.PENDIENTE,
    proveedor_id: uuid.UUID | None = None,
    limite: Annotated[int, Query(ge=1, le=100)] = 25,
    desplazamiento: Annotated[int, Query(ge=0)] = 0,
) -> Pagina[CuentaPorPagarSalida]:
    cuentas, total = pagar.listar(sesion, estado, proveedor_id, limite, desplazamiento)
    return Pagina(elementos=cuentas, total=total)


@router_por_pagar.get("/cuentas-por-pagar/resumen")
def resumen_por_pagar(sesion: SesionBD, _: PuedePagar) -> ResumenPorPagar:
    return pagar.resumen(sesion)


@router_por_pagar.get("/cuentas-por-pagar/{cuenta_id}")
def obtener_por_pagar(
    cuenta_id: uuid.UUID, sesion: SesionBD, _: PuedePagar
) -> CuentaPorPagarDetalle:
    return pagar.obtener(sesion, cuenta_id)


@router_por_pagar.post("/cuentas-por-pagar/{cuenta_id}/pagos", status_code=status.HTTP_201_CREATED)
def pagar_cuenta(
    cuenta_id: uuid.UUID,
    datos: PagoProveedorCrear,
    clave: ClaveIdempotencia,
    sesion: SesionBD,
    actor: PuedePagar,
    respuesta: Response,
) -> CuentaPorPagarDetalle:
    cuenta, es_nuevo = pagar.registrar_pago(sesion, cuenta_id, datos, clave, actor)
    if not es_nuevo:
        respuesta.status_code = status.HTTP_200_OK
    return cuenta


@router_por_pagar.post("/pagos-proveedor/{pago_id}/anular")
def anular_pago(
    pago_id: uuid.UUID, datos: Anulacion, sesion: SesionBD, actor: PuedePagar
) -> CuentaPorPagarDetalle:
    return pagar.anular_pago(sesion, pago_id, datos.motivo, actor)
