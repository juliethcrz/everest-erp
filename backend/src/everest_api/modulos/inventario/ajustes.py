"""Ajustes de inventario (RF-038) y saldos iniciales (RF-040).

Para lo que no entra por una compra ni sale por una venta: un conteo físico que no cuadra,
una pieza dañada, el inventario con que arranca el sistema. Siempre con motivo y
responsable, y siempre por el kardex: el stock nunca se digita.
"""

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from everest_api.core.errores import ErrorDeNegocio, NoEncontrado
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.catalogo.modelos import Variante
from everest_api.modulos.inventario.esquemas import AjusteCrear, AjusteSalida, TipoAjuste
from everest_api.modulos.inventario.modelos import Lote, Movimiento, MovimientoLote, TipoMovimiento
from everest_api.modulos.inventario.peps import LoteDisponible, StockInsuficiente, asignar_peps
from everest_api.modulos.inventario.servicio import validar_sede
from everest_api.modulos.nucleo import auditoria

DOCUMENTO = "AJUSTE"
_TIPOS = {
    TipoAjuste.ENTRADA: TipoMovimiento.ENTRADA_AJUSTE,
    TipoAjuste.SALDO_INICIAL: TipoMovimiento.ENTRADA_SALDO_INICIAL,
    TipoAjuste.SALIDA: TipoMovimiento.SALIDA_AJUSTE,
}


def _entrada(datos: AjusteCrear, actor: UsuarioActual, ahora: datetime) -> tuple[Lote, Decimal]:
    costo = datos.costo_unitario or Decimal(0)
    lote = Lote(
        variante_id=datos.variante_id,
        sede_id=datos.sede_id,
        fecha_entrada=ahora,
        costo_unitario=costo,
        cantidad_inicial=datos.cantidad,
        cantidad_disponible=datos.cantidad,
        origen_tipo=DOCUMENTO,
        creado_por=actor.id,
    )
    return lote, costo * datos.cantidad


def registrar_ajuste(sesion: Session, datos: AjusteCrear, actor: UsuarioActual) -> AjusteSalida:
    validar_sede(sesion, datos.sede_id)
    variante = sesion.get(Variante, datos.variante_id)
    if variante is None:
        raise NoEncontrado("La variante no existe")

    ahora = datetime.now(UTC)
    tipo = _TIPOS[datos.tipo]
    if datos.tipo == TipoAjuste.SALIDA:
        lotes = list(
            sesion.scalars(
                select(Lote)
                .where(
                    Lote.variante_id == variante.id,
                    Lote.sede_id == datos.sede_id,
                    Lote.cantidad_disponible > 0,
                )
                .order_by(Lote.fecha_entrada, Lote.creado_en, Lote.id)
                .with_for_update()
            )
        )
        try:
            consumos = asignar_peps(
                [
                    LoteDisponible(lote.id, lote.cantidad_disponible, lote.costo_unitario)
                    for lote in lotes
                ],
                datos.cantidad,
            )
        except StockInsuficiente as error:
            raise ErrorDeNegocio(
                f"Solo hay {error.disponible} unidades de {variante.sku} en la sede"
            ) from None
        por_id = {lote.id: lote for lote in lotes}
        for consumo in consumos:
            por_id[consumo.lote_id].cantidad_disponible -= consumo.cantidad
        detalle = [
            MovimientoLote(lote_id=c.lote_id, cantidad=c.cantidad, costo_unitario=c.costo_unitario)
            for c in consumos
        ]
        costo_total = sum((c.costo_total for c in consumos), Decimal(0))
    else:
        lote, costo_total = _entrada(datos, actor, ahora)
        sesion.add(lote)
        sesion.flush()
        detalle = [
            MovimientoLote(
                lote_id=lote.id, cantidad=datos.cantidad, costo_unitario=lote.costo_unitario
            )
        ]

    movimiento = Movimiento(
        variante_id=variante.id,
        sede_id=datos.sede_id,
        tipo=tipo,
        fecha=ahora,
        cantidad=datos.cantidad,
        costo_total=costo_total,
        documento_tipo=DOCUMENTO,
        observaciones=datos.motivo,
        creado_por=actor.id,
        lotes=detalle,
    )
    sesion.add(movimiento)
    sesion.flush()
    auditoria.registrar(
        sesion,
        entidad="Variante",
        entidad_id=variante.id,
        accion=f"AJUSTE_{datos.tipo}",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        despues={"cantidad": datos.cantidad, "costo": str(costo_total), "motivo": datos.motivo},
    )
    saldo = sesion.scalar(
        select(func.coalesce(func.sum(Lote.cantidad_disponible), 0)).where(
            Lote.variante_id == variante.id, Lote.sede_id == datos.sede_id
        )
    )
    sesion.commit()
    return AjusteSalida(
        movimiento_id=movimiento.id,
        tipo=tipo,
        cantidad=datos.cantidad,
        costo_total=costo_total,
        saldo=saldo or 0,
    )
