"""Los datos reales que alimentan cada simulador (pantalla 11).

Cada función trae lo que necesita de los módulos donde vive el dato y le pasa los
números a `simuladores`, que hace las cuentas.
"""

import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import ROUND_FLOOR, Decimal

from sqlalchemy import Date, case, cast, extract, func, select
from sqlalchemy.orm import Session

from everest_api.modulos.cartera.modelos import CuentaPorCobrar, EstadoCuenta
from everest_api.modulos.catalogo.modelos import Producto, Variante
from everest_api.modulos.clientes import metricas
from everest_api.modulos.compras.modelos import Compra, EstadoCompra, OrdenCompra
from everest_api.modulos.configuracion.servicio import obtener_empresa
from everest_api.modulos.estadisticas.clientes import dias_de_pago
from everest_api.modulos.finanzas.resultado import BOGOTA, CERO
from everest_api.modulos.inteligencia import simuladores as sim
from everest_api.modulos.inteligencia.esquemas import (
    CapacidadDeRetiro,
    ClientesNecesarios,
    CostoQuiebreInventario,
    CupoSugerido,
    EscenarioFinanciacion,
    EvaluacionProveedor,
    MesDeRetiro,
    PerfilDeRiesgo,
    ProductoAgotado,
    ProveedorActual,
    PuntoDePartida,
    ReactivacionInactivos,
    SensibilidadCostos,
)
from everest_api.modulos.inventario.modelos import Movimiento
from everest_api.modulos.proyecciones import modelo
from everest_api.modulos.proyecciones.esquemas import Base
from everest_api.modulos.tablero.servicio import hoy
from everest_api.modulos.terceros.modelos import Tercero
from everest_api.modulos.ventas.modelos import EstadoVenta, ItemVenta, Venta

DIAS_DORMIDA = 90
DIAS_ANALISIS = 365
DIAS_MORA_SIN_CUPO = 30
MULTIPLICADOR_PRUDENCIA = {
    PerfilDeRiesgo.CONSERVADOR: Decimal("0.6"),
    PerfilDeRiesgo.MODERADO: Decimal(1),
    PerfilDeRiesgo.FLEXIBLE: Decimal("1.4"),
}
REDONDEO_CUPO = Decimal(10000)


# --- Punto de partida -------------------------------------------------------------


@dataclass(frozen=True)
class _Proveedor:
    proveedor_id: uuid.UUID | None
    nombre: str | None
    dias: int | None
    flete_pct: Decimal


def _proveedor_principal(sesion: Session) -> _Proveedor:
    """El proveedor al que más se le compró en el último año, con sus tiempos reales."""
    desde = datetime.now(BOGOTA) - timedelta(days=DIAS_ANALISIS)
    vigente = (Compra.estado == EstadoCompra.REGISTRADA, Compra.fecha >= desde)
    fila = sesion.execute(
        select(Compra.proveedor_id, Tercero.nombre)
        .join(Tercero, Tercero.id == Compra.proveedor_id)
        .where(*vigente)
        .group_by(Compra.proveedor_id, Tercero.nombre)
        .order_by(func.sum(Compra.subtotal).desc())
        .limit(1)
    ).one_or_none()
    if fila is None:
        return _Proveedor(None, None, None, CERO)
    proveedor_id, nombre = fila
    subtotal, transporte = sesion.execute(
        select(func.sum(Compra.subtotal), func.sum(Compra.transporte)).where(
            *vigente, Compra.proveedor_id == proveedor_id
        )
    ).one()
    dias = sesion.scalar(
        select(func.avg(extract("epoch", Compra.fecha - OrdenCompra.fecha) / 86400))
        .join(OrdenCompra, OrdenCompra.id == Compra.orden_id)
        .where(*vigente, Compra.proveedor_id == proveedor_id)
    )
    return _Proveedor(
        proveedor_id,
        nombre,
        round(dias) if dias is not None else None,
        sim.un_decimal(100 * transporte / subtotal) if subtotal else CERO,
    )


def _inactivos(sesion: Session) -> list[metricas.Agregado]:
    return [
        a for a in metricas.agregados(sesion).values() if (a.dias_desde_ultima or 0) > DIAS_DORMIDA
    ]


def punto_de_partida(sesion: Session) -> PuntoDePartida:
    datos = modelo.base(sesion)
    ultimo = next((m for m in reversed(datos.meses)), None)
    proveedor = _proveedor_principal(sesion)
    return PuntoDePartida(
        vendido_ultimo_mes=ultimo.ventas if ultimo else CERO,
        ultimo_mes=ultimo.mes if ultimo else hoy().strftime("%Y-%m"),
        margen_bruto_pct=datos.margen_bruto_pct,
        ticket_promedio=datos.ticket_promedio,
        caja_hoy=datos.caja_hoy,
        meta_mensual=obtener_empresa(sesion).meta_ventas_mensual,
        inactivos=len(_inactivos(sesion)),
        proveedor=ProveedorActual(
            proveedor_id=proveedor.proveedor_id,
            nombre=proveedor.nombre,
            dias_entrega=proveedor.dias,
            flete_pct=proveedor.flete_pct,
        ),
        retiro_mensual=modelo.supuestos(sesion).retiro_mensual,
        suficiente=datos.suficiente,
    )


# --- 1, 2, 3, 7 y 8: cuentas sobre la base ---------------------------------------


def clientes_necesarios(sesion: Session, meta: Decimal) -> ClientesNecesarios:
    datos = modelo.base(sesion)
    compras_por_cliente = (
        datos.ventas_por_mes / datos.clientes_por_mes if datos.clientes_por_mes else Decimal(1)
    )
    return sim.clientes_necesarios(
        meta,
        datos.ticket_promedio,
        compras_por_cliente,
        datos.dias_con_ventas_por_mes,
        max((m.ventas for m in datos.meses), default=CERO),
    )


def reactivacion_inactivos(sesion: Session, vuelven: int) -> ReactivacionInactivos:
    """Lo que compraba en promedio cada inactivo por cada mes que estuvo activa."""
    datos = modelo.base(sesion)
    inactivos = _inactivos(sesion)
    mensuales = []
    for a in inactivos:
        if a.primera is None or a.ultima is None:
            continue
        meses = max(1, round((a.ultima - a.primera).days / 30) + 1)
        mensuales.append(a.total / meses)
    promedio = sum(mensuales, CERO) / len(mensuales) if mensuales else CERO
    return sim.reactivacion_inactivos(
        len(inactivos), vuelven, promedio, datos.margen_bruto_pct, datos.proporcion_sin_iva
    )


def _costo_mensual(datos: Base) -> Decimal:
    """Lo que cuesta reponer lo que se vende en un mes normal."""
    return datos.base_mensual * datos.proporcion_sin_iva * (1 - datos.margen_bruto_pct / 100)


def evaluacion_proveedor(
    sesion: Session,
    descuento_pct: Decimal,
    dias_entrega: int,
    flete_pct: Decimal,
    dias_actual: int | None,
) -> EvaluacionProveedor:
    datos = modelo.base(sesion)
    actual = _proveedor_principal(sesion)
    return sim.evaluacion_proveedor(
        _costo_mensual(datos),
        actual.nombre or "Tu proveedor",
        actual.flete_pct,
        dias_actual if dias_actual is not None else (actual.dias or 0),
        descuento_pct,
        flete_pct,
        dias_entrega,
    )


def sensibilidad_costos(sesion: Session, aumento_pct: Decimal) -> SensibilidadCostos:
    datos = modelo.base(sesion)
    return sim.sensibilidad_costos(
        aumento_pct, datos.margen_bruto_pct, datos.base_mensual, datos.proporcion_sin_iva
    )


def escenario_financiacion(
    sesion: Session, monto: Decimal, interes_pct: Decimal, meses: int, rotaciones: int
) -> EscenarioFinanciacion:
    datos = modelo.base(sesion)
    return sim.escenario_financiacion(monto, interes_pct, meses, datos.margen_bruto_pct, rotaciones)


# --- 4: el costo de estar agotada -------------------------------------------------


@dataclass
class _Kardex:
    sku: str
    nombre: str
    saldo_inicial: int = 0
    cambios: dict[date, int] = field(default_factory=lambda: defaultdict(int))
    vendidas: dict[date, int] = field(default_factory=lambda: defaultdict(int))


def costo_quiebre_inventario(sesion: Session, unidades_extra: int) -> CostoQuiebreInventario:
    """Lo que no se vendió por no tener, reconstruido día a día desde el kardex.

    Un día cuenta como agotado si terminó con cero unidades. Lo que se habría vendido ese
    día es lo que ese producto vende en promedio los días que sí tiene. Con `unidades_extra`
    de mínimo, cada racha de días agotada se habría cubierto hasta esas unidades.
    """
    inicio = hoy() - timedelta(days=DIAS_ANALISIS)
    inicio_dt = datetime.combine(inicio, datetime.min.time(), BOGOTA)
    dia = cast(func.timezone("America/Bogota", Movimiento.fecha), Date)
    signo = case(
        (Movimiento.tipo.startswith("ENTRADA"), Movimiento.cantidad), else_=-Movimiento.cantidad
    )

    kardex: dict[uuid.UUID, _Kardex] = {}
    vendidas_en = (
        select(ItemVenta.variante_id)
        .join(Venta, Venta.id == ItemVenta.venta_id)
        .where(Venta.estado == EstadoVenta.CONFIRMADA, Venta.fecha >= inicio_dt)
    )
    for variante_id, sku, nombre in sesion.execute(
        select(Variante.id, Variante.sku, Producto.nombre)
        .join(Producto, Producto.id == Variante.producto_id)
        .where(Variante.id.in_(vendidas_en))
    ):
        kardex[variante_id] = _Kardex(sku, nombre)
    if not kardex:
        return _sin_agotados(unidades_extra)

    for variante_id, saldo in sesion.execute(
        select(Movimiento.variante_id, func.sum(signo))
        .where(Movimiento.variante_id.in_(list(kardex)), Movimiento.fecha < inicio_dt)
        .group_by(Movimiento.variante_id)
    ):
        kardex[variante_id].saldo_inicial = int(saldo)
    for variante_id, d, cambio, salida in sesion.execute(
        select(
            Movimiento.variante_id,
            dia,
            func.sum(signo),
            func.sum(Movimiento.cantidad).filter(Movimiento.tipo == "SALIDA_VENTA"),
        )
        .where(Movimiento.variante_id.in_(list(kardex)), Movimiento.fecha >= inicio_dt)
        .group_by(Movimiento.variante_id, dia)
    ):
        kardex[variante_id].cambios[d] = int(cambio)
        kardex[variante_id].vendidas[d] = int(salida or 0)

    # Precio, costo y ganancia por unidad de cada producto, de sus propias ventas
    unitarios = {
        vid: (Decimal(precio), Decimal(costo), Decimal(ganancia))
        for vid, precio, costo, ganancia in sesion.execute(
            select(
                ItemVenta.variante_id,
                func.sum(ItemVenta.total) / func.sum(ItemVenta.cantidad),
                func.sum(ItemVenta.costo_total) / func.sum(ItemVenta.cantidad),
                func.sum(ItemVenta.total - ItemVenta.iva_valor - ItemVenta.costo_total)
                / func.sum(ItemVenta.cantidad),
            )
            .join(Venta, Venta.id == ItemVenta.venta_id)
            .where(Venta.estado == EstadoVenta.CONFIRMADA, ItemVenta.variante_id.in_(list(kardex)))
            .group_by(ItemVenta.variante_id)
        )
    }

    productos = []
    total_dias = 0
    perdidas = ganancia_perdida = ganancia_recuperada = capital = CERO
    for variante_id, k in kardex.items():
        saldo = k.saldo_inicial
        # Antes de su primera entrada el producto no existía: eso no es estar agotado
        existe = saldo > 0
        rachas: list[int] = []
        racha = dias_con_stock = vendidas = 0
        for n in range(DIAS_ANALISIS):
            d = inicio + timedelta(days=n + 1)
            if saldo > 0:
                dias_con_stock += 1
                vendidas += k.vendidas.get(d, 0)
            if d in k.cambios:
                existe = True
                saldo += k.cambios[d]
            if not existe:
                continue
            if saldo <= 0:
                racha += 1
            elif racha:
                rachas.append(racha)
                racha = 0
        if racha:
            rachas.append(racha)
        dias = sum(rachas)
        if not dias or not dias_con_stock:
            continue
        ritmo = Decimal(vendidas) / dias_con_stock
        precio, costo, ganancia = unitarios.get(variante_id, (CERO, CERO, CERO))
        unidades = ritmo * dias
        rescatadas = sum((min(Decimal(unidades_extra), ritmo * r) for r in rachas), CERO)
        total_dias += dias
        perdidas += unidades * precio
        ganancia_perdida += unidades * ganancia
        ganancia_recuperada += rescatadas * ganancia
        capital += unidades_extra * costo
        productos.append(
            ProductoAgotado(
                variante_id=variante_id,
                sku=k.sku,
                nombre=k.nombre,
                dias_agotado=dias,
                unidades_perdidas=sim.un_decimal(unidades),
                ventas_perdidas=sim.pesos(unidades * precio),
            )
        )
    productos.sort(key=lambda p: p.ventas_perdidas, reverse=True)
    return CostoQuiebreInventario(
        dias_agotado=total_dias,
        unidades_perdidas=sim.un_decimal(sum((p.unidades_perdidas for p in productos), CERO)),
        ventas_perdidas=sim.pesos(perdidas),
        ganancia_perdida=sim.pesos(ganancia_perdida),
        unidades_extra=unidades_extra,
        capital_extra=sim.pesos(capital),
        ganancia_recuperada=sim.pesos(ganancia_recuperada),
        productos=productos[:10],
    )


def _sin_agotados(unidades_extra: int) -> CostoQuiebreInventario:
    return CostoQuiebreInventario(
        dias_agotado=0,
        unidades_perdidas=CERO,
        ventas_perdidas=CERO,
        ganancia_perdida=CERO,
        unidades_extra=unidades_extra,
        capital_extra=CERO,
        ganancia_recuperada=CERO,
        productos=[],
    )


# --- 5: hasta cuánto le fío -------------------------------------------------------


def _factor_por_pago(dias: Decimal | None) -> tuple[Decimal, str]:
    """Cuántos meses de compra se le pueden fiar según lo que tarda en pagar."""
    if dias is None:
        return Decimal("0.5"), "Sin historial crediticio: cupo inicial de prueba"
    if dias <= 15:
        return Decimal(2), "Pago dentro de los 15 días"
    if dias <= 30:
        return Decimal("1.5"), "Pago dentro de los 30 días"
    if dias <= 45:
        return Decimal(1), "Pago entre 31 y 45 días"
    if dias <= 60:
        return Decimal("0.5"), "Pago entre 46 y 60 días"
    return CERO, "Pago superior a 60 días"


def cupos(sesion: Session, perfil: PerfilDeRiesgo) -> list[CupoSugerido]:
    """Un cupo por cliente según cómo paga, no según la confianza (RF-119).

    El cupo es su compra mensual por un factor que depende de cuántos días tarda en pagar,
    ajustado por el perfil de riesgo elegido. Con mora de más de 30 días no se sugiere cupo.
    """
    desde = datetime.now(BOGOTA) - timedelta(days=DIAS_ANALISIS)
    compras = sesion.execute(
        select(Venta.cliente_id, func.sum(Venta.total), func.min(Venta.fecha))
        .where(Venta.estado == EstadoVenta.CONFIRMADA, Venta.fecha >= desde)
        .group_by(Venta.cliente_id)
    ).all()
    if not compras:
        return []
    ids = [c[0] for c in compras]
    pagos = dias_de_pago(sesion, desde)
    saldos = dict(
        sesion.execute(
            select(CuentaPorCobrar.cliente_id, func.sum(CuentaPorCobrar.saldo))
            .where(
                CuentaPorCobrar.estado == EstadoCuenta.PENDIENTE,
                CuentaPorCobrar.cliente_id.in_(ids),
            )
            .group_by(CuentaPorCobrar.cliente_id)
        ).all()
    )
    limite_mora = hoy() - timedelta(days=DIAS_MORA_SIN_CUPO)
    en_mora = set(
        sesion.scalars(
            select(CuentaPorCobrar.cliente_id).where(
                CuentaPorCobrar.estado == EstadoCuenta.PENDIENTE,
                CuentaPorCobrar.saldo > 0,
                CuentaPorCobrar.fecha_vencimiento < limite_mora,
            )
        )
    )
    personas = {t.id: t for t in sesion.scalars(select(Tercero).where(Tercero.id.in_(ids)))}
    multiplicador = MULTIPLICADOR_PRUDENCIA[perfil]
    salida = []
    for cliente_id, total, primera in compras:
        meses = min(12, max(1, round((datetime.now(BOGOTA) - primera).days / 30)))
        mensual = sim.pesos(total / meses)
        dias = pagos.get(cliente_id)
        factor, razon = _factor_por_pago(dias)
        mora = cliente_id in en_mora
        if mora:
            factor, razon = CERO, "Saldo vencido con más de 30 días de mora"
        cupo = (mensual * factor * multiplicador / REDONDEO_CUPO).quantize(
            Decimal(1), ROUND_FLOOR
        ) * REDONDEO_CUPO
        persona = personas[cliente_id]
        salida.append(
            CupoSugerido(
                cliente_id=cliente_id,
                nombre=persona.nombre,
                compra_mensual=mensual,
                paga_en_dias=round(dias) if dias is not None else None,
                en_mora=mora,
                saldo_actual=saldos.get(cliente_id) or CERO,
                cupo_actual=persona.cupo_credito or CERO,
                cupo_sugerido=cupo,
                razon=razon,
            )
        )
    salida.sort(key=lambda c: (c.cupo_sugerido, c.compra_mensual), reverse=True)
    return salida


# --- 6: cuánto puedo sacar para mí -----------------------------------------------


def capacidad_de_retiro(sesion: Session, retiro: Decimal) -> CapacidadDeRetiro:
    datos = modelo.base(sesion)
    supuestos = modelo.supuestos(sesion)
    meses = modelo.proyectar(
        datos, supuestos.crecimiento_base_pct, retiro, supuestos.reinversion_mensual
    )
    necesita = retiro + supuestos.reinversion_mensual
    primer_rojo = next(
        (m.mes for m in meses if m.caja_al_cierre is not None and m.caja_al_cierre < 0), None
    )
    fijos = datos.gastos_fijos + datos.gastos_fijos_adicionales
    return CapacidadDeRetiro(
        retiro_mensual=retiro,
        para_vivir=modelo.venta_necesaria(
            fijos + necesita, datos.margen_bruto_pct, datos.proporcion_sin_iva
        ),
        meses_que_no_alcanzan=sum(1 for m in meses if m.ganancia_operativa < necesita),
        caja_al_cerrar=meses[-1].caja_al_cierre if meses else None,
        primer_mes_sin_caja=primer_rojo,
        falta_contar_caja=datos.caja_hoy is None,
        meses=[
            MesDeRetiro(
                mes=m.mes,
                ganancia_operativa=m.ganancia_operativa,
                alcanza=m.ganancia_operativa >= necesita,
                caja_al_cierre=m.caja_al_cierre,
            )
            for m in meses
        ],
    )
