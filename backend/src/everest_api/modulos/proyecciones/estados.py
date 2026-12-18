"""Las pestañas formales de Proyecciones: estado de resultados, punto de equilibrio,
balance y flujo de caja (pantalla 10).

Nada se teclea aquí: cada número sale de las ventas, compras, gastos, cartera y cuentas
por pagar registradas, o del modelo compartido para lo que viene.
"""

from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from everest_api.modulos.cartera.modelos import (
    CuentaPorCobrar,
    EstadoCuenta,
    MovimientoSaldoCliente,
)
from everest_api.modulos.compras import pagar
from everest_api.modulos.compras.modelos import (
    Compra,
    CuentaPorPagar,
    EstadoCompra,
    EstadoCuentaPorPagar,
    FormaPagoCompra,
    MovimientoSaldoProveedor,
)
from everest_api.modulos.estadisticas.clientas import dias_de_pago
from everest_api.modulos.estadisticas.periodo import sumar_meses
from everest_api.modulos.estadisticas.plata import cartera_al
from everest_api.modulos.finanzas import resultado
from everest_api.modulos.finanzas.resultado import BOGOTA, CERO, Periodo, porcentaje
from everest_api.modulos.gastos.modelos import CategoriaGasto, EstadoGasto, Gasto
from everest_api.modulos.inventario.modelos import Lote
from everest_api.modulos.proyecciones import modelo
from everest_api.modulos.proyecciones.esquemas import (
    Balance,
    Escenario,
    EstadoDeResultados,
    EstadosDeResultados,
    FlujoDeCajaMensual,
    GastoPorCategoria,
    MesDeCaja,
    MetaDelMes,
    Partida,
    Proyeccion,
    PuntoDeEquilibrio,
)
from everest_api.modulos.tablero.servicio import hoy
from everest_api.modulos.ventas.modelos import DevolucionVenta, EstadoVenta, ItemVenta, Venta

UNO = Decimal(1)
COLCHON = Decimal("1.10")  # un 10 % por encima de la meta, por si el mes se tuerce
DIAS_DE_PAGO_SIN_HISTORIAL = 30
MESES_PROYECTADOS_DE_CAJA = 2


def _pesos(valor: Decimal) -> Decimal:
    return valor.quantize(UNO, ROUND_HALF_UP)


def _meses_hasta_hoy(n: int) -> list[tuple[Periodo, bool]]:
    """Los últimos n meses, el actual (en curso, hasta hoy) al final."""
    actual = hoy().replace(day=1)
    salida = []
    for k in range(n - 1, -1, -1):
        inicio = sumar_meses(actual, -k)
        completo = Periodo.mes(inicio.year, inicio.month)
        en_curso = k == 0
        salida.append((Periodo(completo.desde, min(completo.hasta, hoy())), en_curso))
    return salida


def _cierre(periodo: Periodo) -> datetime:
    return min(periodo.fin, datetime.now(BOGOTA))


# --- Proyecciones -----------------------------------------------------------------


def proyeccion(sesion: Session, escenario: Escenario) -> Proyeccion:
    datos = modelo.base(sesion)
    fila = modelo.supuestos(sesion)
    crecimiento = modelo.crecimiento(fila, escenario)
    meses = modelo.proyectar(datos, crecimiento, fila.retiro_mensual, fila.reinversion_mensual)
    vendido = sum((m.vendido for m in meses), CERO)
    operativa = sum((m.ganancia_operativa for m in meses), CERO)
    pico = max(meses, key=lambda m: m.vendido)
    return Proyeccion(
        escenario=escenario,
        crecimiento_mensual_pct=crecimiento,
        meses=meses,
        vendido_total=vendido,
        ganancia_operativa_total=operativa,
        margen_operativo_pct=porcentaje(operativa, vendido),
        mes_pico=pico.mes,
        vendido_pico=pico.vendido,
        pico_sobre_normal_pct=porcentaje(pico.vendido - datos.base_mensual, datos.base_mensual),
        meses_que_cubren_vivir=sum(1 for m in meses if (m.cubre_vivir_pct or 0) >= 100),
    )


# --- Estado de resultados ---------------------------------------------------------


def estado_de_resultados(
    sesion: Session, periodo: Periodo, etiqueta: str, en_curso: bool
) -> EstadoDeResultados:
    """Ventas brutas, descuentos, devoluciones, costo y gastos de un período.

    Las ventas netas son las del resultado del período, la misma cifra de todas las
    pantallas; las brutas se reconstruyen sumándoles los descuentos y las devoluciones,
    así el estado siempre cuadra al peso.
    """
    datos = resultado.resultado_ventas(sesion, periodo)
    descuentos = sesion.scalar(
        select(func.coalesce(func.sum(ItemVenta.descuento * 100 / (100 + ItemVenta.iva_pct)), 0))
        .join(Venta, Venta.id == ItemVenta.venta_id)
        .where(
            Venta.estado == EstadoVenta.CONFIRMADA,
            Venta.fecha >= periodo.inicio,
            Venta.fecha < periodo.fin,
        )
    )
    devoluciones = sesion.scalar(
        select(func.coalesce(func.sum(DevolucionVenta.valor - DevolucionVenta.iva), 0))
        .join(Venta, Venta.id == DevolucionVenta.venta_id)
        .where(
            Venta.estado == EstadoVenta.CONFIRMADA,
            DevolucionVenta.fecha >= periodo.inicio,
            DevolucionVenta.fecha < periodo.fin,
        )
    )
    descuentos = _pesos(Decimal(descuentos or 0))
    devoluciones = Decimal(devoluciones or 0)
    netas = datos.ventas - datos.iva
    gastos = resultado.gastos(sesion, periodo)
    operacional = datos.ganancia_bruta - gastos
    por_categoria = sesion.execute(
        select(CategoriaGasto.nombre, func.sum(Gasto.valor))
        .join(Gasto, Gasto.categoria_id == CategoriaGasto.id)
        .where(
            Gasto.estado == EstadoGasto.REGISTRADO,
            Gasto.fecha >= periodo.desde,
            Gasto.fecha <= periodo.hasta,
        )
        .group_by(CategoriaGasto.nombre)
        .order_by(func.sum(Gasto.valor).desc())
    ).all()
    cierre = _cierre(periodo)
    return EstadoDeResultados(
        mes=etiqueta,
        en_curso=en_curso,
        numero_ventas=datos.numero_ventas,
        clientas=datos.clientes,
        ventas_brutas=netas + descuentos + devoluciones,
        descuentos=descuentos,
        devoluciones=devoluciones,
        ventas_netas=netas,
        costo_de_ventas=datos.costo,
        utilidad_bruta=datos.ganancia_bruta,
        margen_bruto_pct=datos.margen_bruto_pct,
        gastos=gastos,
        utilidad_operacional=operacional,
        margen_operacional_pct=porcentaje(operacional, netas),
        por_cobrar_al_cierre=cartera_al(sesion, cierre),
        por_pagar_al_cierre=pagar.por_pagar_al(sesion, cierre),
        gastos_por_categoria=[GastoPorCategoria(categoria=n, valor=v) for n, v in por_categoria],
    )


def estados_de_resultados(sesion: Session, meses: int) -> EstadosDeResultados:
    dia = hoy()
    return EstadosDeResultados(
        meses=[
            estado_de_resultados(sesion, p, p.desde.strftime("%Y-%m"), en_curso)
            for p, en_curso in _meses_hasta_hoy(meses)
        ],
        acumulado_del_anio=estado_de_resultados(
            sesion, Periodo(date(dia.year, 1, 1), dia), str(dia.year), True
        ),
    )


# --- Punto de equilibrio ----------------------------------------------------------


def punto_de_equilibrio(sesion: Session) -> PuntoDeEquilibrio:
    """Para no perder y para vivir de esto, repartido por temporada.

    El índice de cada mes se normaliza para que los 12 promedien 1: así la suma de las
    metas del año es exactamente 12 veces la meta de un mes normal. Enero pide menos y
    diciembre más, pero el año completo cubre lo mismo.
    """
    datos = modelo.base(sesion)
    fila = modelo.supuestos(sesion)
    promedio = sum(datos.indices, CERO) / 12
    factores = [i / promedio for i in datos.indices]
    no_perder, vivir = datos.para_no_perder, datos.para_vivir

    proximos = []
    inicio = hoy().replace(day=1)
    for k in range(12):
        mes = sumar_meses(inicio, k)
        factor = factores[mes.month - 1]
        meta = _pesos(vivir * factor) if vivir is not None else CERO
        proximos.append(
            MetaDelMes(
                mes=mes.strftime("%Y-%m"),
                indice=datos.indices[mes.month - 1],
                minimo=_pesos(no_perder * factor) if no_perder is not None else CERO,
                meta=meta,
                con_colchon=_pesos(meta * COLCHON),
            )
        )

    revisados = datos.meses[-12:]
    sobre_no_perder = sobre_vivir = 0
    for m in revisados:
        factor = factores[int(m.mes[5:]) - 1]
        if no_perder is not None and m.ventas >= no_perder * factor:
            sobre_no_perder += 1
        if vivir is not None and m.ventas >= vivir * factor:
            sobre_vivir += 1
    ultimo = revisados[-1] if revisados else None
    return PuntoDeEquilibrio(
        para_no_perder=no_perder,
        para_vivir=vivir,
        gastos_del_negocio=datos.gastos_fijos + datos.gastos_fijos_adicionales,
        retiro_y_reinversion=fila.retiro_mensual + fila.reinversion_mensual,
        margen_bruto_pct=datos.margen_bruto_pct,
        ultimo_mes=ultimo.mes if ultimo else None,
        vendido_ultimo_mes=ultimo.ventas if ultimo else None,
        meses_sobre_no_perder=sobre_no_perder,
        meses_sobre_vivir=sobre_vivir,
        meses_revisados=len(revisados),
        proximos_12=proximos,
    )


# --- Balance ----------------------------------------------------------------------


def balance(sesion: Session) -> Balance:
    """Qué tiene el negocio, qué debe y qué es de la dueña, hoy."""
    datos = modelo.base(sesion)
    inventario = (
        sesion.scalar(
            select(func.coalesce(func.sum(Lote.cantidad_disponible * Lote.costo_unitario), 0))
        )
        or CERO
    )
    cartera = (
        sesion.scalar(
            select(func.coalesce(func.sum(CuentaPorCobrar.saldo), 0)).where(
                CuentaPorCobrar.estado == EstadoCuenta.PENDIENTE
            )
        )
        or CERO
    )
    a_favor_proveedores = (
        sesion.scalar(select(func.coalesce(func.sum(MovimientoSaldoProveedor.valor), 0))) or CERO
    )
    a_favor_clientas = (
        sesion.scalar(select(func.coalesce(func.sum(MovimientoSaldoCliente.valor), 0))) or CERO
    )
    caja = datos.caja_hoy

    activos_brutos = [
        ("Caja y bancos", caja or CERO),
        ("Inventario al costo", Decimal(inventario)),
        ("Cartera: lo que te deben", Decimal(cartera)),
        ("Saldo a favor con proveedores", Decimal(a_favor_proveedores)),
    ]
    total_activos = sum((v for _, v in activos_brutos), CERO)
    deudas = pagar.resumen(sesion).por_proveedor
    pasivos_brutos = [(f"Proveedor {d.proveedor}", d.saldo) for d in deudas]
    if a_favor_clientas:
        pasivos_brutos.append(("Saldo a favor de clientas", Decimal(a_favor_clientas)))
    total_pasivos = sum((v for _, v in pasivos_brutos), CERO)
    return Balance(
        fecha=hoy(),
        caja_contada=caja is not None,
        activos=[
            Partida(nombre=n, valor=v, participacion_pct=porcentaje(v, total_activos))
            for n, v in activos_brutos
            if v
        ],
        total_activos=total_activos,
        pasivos=[
            Partida(nombre=n, valor=v, participacion_pct=porcentaje(v, total_pasivos))
            for n, v in pasivos_brutos
        ],
        total_pasivos=total_pasivos,
        patrimonio=total_activos - total_pasivos,
        activos_por_cada_peso_de_deuda=(total_activos / total_pasivos).quantize(Decimal("0.01"))
        if total_pasivos
        else None,
        no_disponible_pct=porcentaje(total_activos - (caja or CERO), total_activos),
    )


# --- Flujo de caja ----------------------------------------------------------------


def _mes_real(sesion: Session, periodo: Periodo, caja_hoy: Decimal | None) -> MesDeCaja:
    f = resultado.flujo_de_caja(sesion, periodo)
    caja = None
    if caja_hoy is not None:
        despues = Periodo(periodo.hasta + timedelta(days=1), hoy())
        caja = (
            caja_hoy
            if periodo.hasta >= hoy()
            else caja_hoy - resultado.flujo_de_caja(sesion, despues).neto
        )
    return MesDeCaja(
        mes=periodo.desde.strftime("%Y-%m"),
        proyectado=False,
        cobrado_de_ventas=f.cobrado_de_contado,
        abonos_de_cartera=f.abonos_de_cartera,
        pagos_a_proveedores=f.compras_de_contado + f.pagos_a_proveedores,
        gastos=f.gastos,
        otros=f.reembolsos_de_proveedores - f.reembolsos_a_clientes,
        flujo_del_mes=f.neto,
        caja_al_cerrar=caja,
    )


def _cartera_esperada(sesion: Session, limites: list[date]) -> tuple[list[Decimal], Decimal]:
    """Reparte la cartera de hoy en los meses proyectados según lo que tarda cada clienta.

    Una deuda se espera el día de la venta más los días que esa clienta suele tardar en
    pagar; lo ya atrasado se espera en el primer mes proyectado.
    """
    pagos = dias_de_pago(sesion, datetime.now(BOGOTA) - timedelta(days=365))
    cuentas = sesion.execute(
        select(CuentaPorCobrar.cliente_id, CuentaPorCobrar.saldo, Venta.fecha)
        .join(Venta, Venta.id == CuentaPorCobrar.venta_id)
        .where(CuentaPorCobrar.estado == EstadoCuenta.PENDIENTE, CuentaPorCobrar.saldo > 0)
    ).all()
    por_mes = [CERO] * len(limites)
    lenta = CERO
    for cliente_id, saldo, fecha in cuentas:
        dias = pagos.get(cliente_id, Decimal(DIAS_DE_PAGO_SIN_HISTORIAL))
        esperada = fecha.astimezone(BOGOTA).date() + timedelta(days=int(dias))
        for i, limite in enumerate(limites):
            if esperada <= limite:
                por_mes[i] += saldo
                break
        else:
            lenta += saldo
    return por_mes, lenta


def _vencimientos_por_pagar(sesion: Session, limites: list[date]) -> list[Decimal]:
    por_mes = [CERO] * len(limites)
    for saldo, vence in sesion.execute(
        select(CuentaPorPagar.saldo, CuentaPorPagar.fecha_vencimiento).where(
            CuentaPorPagar.estado == EstadoCuentaPorPagar.PENDIENTE
        )
    ):
        for i, limite in enumerate(limites):
            if vence <= limite:
                por_mes[i] += saldo
                break
    return por_mes


def _proporcion(sesion: Session) -> tuple[Decimal, Decimal]:
    """Qué parte de las ventas se fía y qué parte de las compras se hace a crédito."""
    desde = datetime.now(BOGOTA) - timedelta(days=365)
    vendido = (
        sesion.scalar(
            select(func.coalesce(func.sum(Venta.total), 0)).where(
                Venta.estado == EstadoVenta.CONFIRMADA, Venta.fecha >= desde
            )
        )
        or CERO
    )
    fiado = (
        sesion.scalar(
            select(func.coalesce(func.sum(CuentaPorCobrar.valor_inicial), 0))
            .join(Venta, Venta.id == CuentaPorCobrar.venta_id)
            .where(CuentaPorCobrar.estado != EstadoCuenta.ANULADA, Venta.fecha >= desde)
        )
        or CERO
    )
    comprado = sesion.execute(
        select(
            func.coalesce(func.sum(Compra.total), 0),
            func.coalesce(
                func.sum(Compra.total).filter(Compra.forma_pago == FormaPagoCompra.CREDITO), 0
            ),
        ).where(Compra.estado == EstadoCompra.REGISTRADA, Compra.fecha >= desde)
    ).one()
    return (
        Decimal(fiado) / vendido if vendido else CERO,
        Decimal(comprado[1]) / comprado[0] if comprado[0] else CERO,
    )


def flujo_de_caja(sesion: Session, meses: int) -> FlujoDeCajaMensual:
    """Los últimos meses reales y los dos siguientes proyectados.

    En lo proyectado:
    - Entra de contado la parte de lo vendido que no se suele fiar, más la cartera de hoy
      según lo que tarda cada clienta. Lo que se fíe en esos meses se cobra después.
    - Sale lo que vence con los proveedores, la reposición de lo vendido (de contado ya, a
      crédito al mes siguiente), los gastos fijos y el retiro con la reinversión.
    """
    datos = modelo.base(sesion)
    fila = modelo.supuestos(sesion)
    reales = [_mes_real(sesion, p, datos.caja_hoy) for p, _ in _meses_hasta_hoy(meses)]

    proyeccion_base = modelo.proyectar(
        datos,
        fila.crecimiento_base_pct,
        fila.retiro_mensual,
        fila.reinversion_mensual,
        meses=MESES_PROYECTADOS_DE_CAJA + 1,
    )[1:]
    inicio = hoy().replace(day=1)
    limites = [
        Periodo.mes(m.year, m.month).hasta
        for m in (sumar_meses(inicio, k + 1) for k in range(MESES_PROYECTADOS_DE_CAJA))
    ]
    cartera, lenta = _cartera_esperada(sesion, limites)
    por_pagar = _vencimientos_por_pagar(sesion, limites)
    fiado, a_credito = _proporcion(sesion)
    gastos_mes = datos.gastos_fijos + datos.gastos_fijos_adicionales
    retiro = fila.retiro_mensual + fila.reinversion_mensual

    caja = datos.caja_hoy
    proyectados = []
    costo_anterior = CERO
    for i, mes in enumerate(proyeccion_base):
        costo = mes.costo
        # Lo que se vende se repone: lo de contado sale ya y lo de crédito al mes siguiente
        # (el primer mes, lo de crédito ya está en las cuentas por pagar de hoy)
        reposicion = costo * (1 - a_credito) + (costo_anterior * a_credito if i else CERO)
        entra_contado = _pesos(mes.vendido * (1 - fiado))
        sale_proveedores = _pesos(por_pagar[i] + reposicion)
        neto = entra_contado + cartera[i] - sale_proveedores - gastos_mes - retiro
        if caja is not None:
            caja += neto
        proyectados.append(
            MesDeCaja(
                mes=mes.mes,
                proyectado=True,
                cobrado_de_ventas=entra_contado,
                abonos_de_cartera=cartera[i],
                pagos_a_proveedores=sale_proveedores,
                gastos=gastos_mes,
                otros=-retiro,
                flujo_del_mes=neto,
                caja_al_cerrar=caja,
            )
        )
        costo_anterior = costo
    return FlujoDeCajaMensual(
        meses=reales + proyectados, cartera_esperada=sum(cartera, CERO), cartera_lenta=lenta
    )
