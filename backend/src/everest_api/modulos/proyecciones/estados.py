"""Las pestañas formales de Proyecciones: estado de resultados, punto de equilibrio,
estado de situación financiera y estado de flujos de efectivo (pantalla 10).

La presentación sigue la NIIF para las Pymes: resultados por función (sección 5),
partidas corrientes y no corrientes (sección 4) y flujos por el método directo (sección 7).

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
from everest_api.modulos.estadisticas.clientes import dias_de_pago
from everest_api.modulos.estadisticas.periodo import sumar_meses
from everest_api.modulos.estadisticas.recaudo import cartera_al
from everest_api.modulos.finanzas import resultado
from everest_api.modulos.finanzas.resultado import BOGOTA, CERO, Periodo, porcentaje
from everest_api.modulos.gastos.modelos import CategoriaGasto, EstadoGasto, Gasto, GrupoGasto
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
    ResumenEscenario,
    SeccionGasto,
    Subpartida,
)
from everest_api.modulos.tablero.servicio import hoy
from everest_api.modulos.ventas.modelos import DevolucionVenta, EstadoVenta, ItemVenta, Venta

UNO = Decimal(1)
MARGEN_DE_SEGURIDAD = Decimal("1.10")  # un 10 % sobre las ventas objetivo
DIAS_DE_PAGO_SIN_HISTORIAL = 30
MESES_PROYECTADOS_DE_CAJA = 2
SECCIONES = {
    GrupoGasto.ADMINISTRATIVO: SeccionGasto.ADMINISTRACION,
    GrupoGasto.OPERATIVO: SeccionGasto.VENTAS,
    GrupoGasto.MARKETING: SeccionGasto.VENTAS,
    GrupoGasto.FINANCIERO: SeccionGasto.FINANCIEROS,
    GrupoGasto.EXTRAORDINARIO: SeccionGasto.OTROS,
}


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


def proyeccion(sesion: Session) -> Proyeccion:
    datos = modelo.base(sesion)
    fila = modelo.supuestos(sesion)
    modelo.registrar_mes_en_curso(sesion, datos)
    meses = modelo.proyectar(datos, fila.retiro_mensual, fila.reinversion_mensual)
    gastos = sum((m.gastos for m in meses), CERO)
    factor = datos.proporcion_sin_iva * datos.margen_bruto_pct / 100

    def resumen(escenario: Escenario, ventas: Decimal) -> ResumenEscenario:
        operacional = _pesos(ventas * factor) - gastos
        return ResumenEscenario(
            escenario=escenario,
            ventas=ventas,
            utilidad_operacional=operacional,
            margen_operacional_pct=porcentaje(operacional, ventas * datos.proporcion_sin_iva),
        )

    pico = max(meses, key=lambda m: m.ventas)
    return Proyeccion(
        meses=meses,
        escenarios=[
            resumen(Escenario.CONSERVADOR, sum((m.ventas_conservador for m in meses), CERO)),
            resumen(Escenario.BASE, sum((m.ventas for m in meses), CERO)),
            resumen(Escenario.OPTIMISTA, sum((m.ventas_optimista for m in meses), CERO)),
        ],
        tendencia_mensual_pct=datos.tendencia_mensual_pct,
        mes_pico=pico.mes,
        ventas_pico=pico.ventas,
        pico_sobre_normal_pct=porcentaje(pico.ventas - datos.base_mensual, datos.base_mensual),
        meses_que_cubren_objetivo=sum(1 for m in meses if (m.cobertura_objetivo_pct or 0) >= 100),
        suficiente=datos.suficiente,
    )


# --- Estado de resultados ---------------------------------------------------------


def estado_de_resultados(
    sesion: Session, periodo: Periodo, etiqueta: str, en_curso: bool
) -> EstadoDeResultados:
    """Estado de resultados por función de un período, sin IVA.

    Los ingresos netos son los del resultado del período, la misma cifra de todas las
    pantallas; los brutos se reconstruyen sumándoles los descuentos y las devoluciones,
    así el estado siempre cuadra al peso. Los gastos se agrupan por la sección que su
    categoría tiene en Gastos: administración, ventas, financieros y otros.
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
    netos = datos.ventas - datos.iva
    brutos = netos + descuentos + devoluciones
    vendido, a_credito = sesion.execute(
        select(
            func.coalesce(func.sum(Venta.total), 0),
            func.coalesce(
                select(func.sum(CuentaPorCobrar.valor_inicial))
                .join(Venta, Venta.id == CuentaPorCobrar.venta_id)
                .where(
                    CuentaPorCobrar.estado != EstadoCuenta.ANULADA,
                    Venta.estado == EstadoVenta.CONFIRMADA,
                    Venta.fecha >= periodo.inicio,
                    Venta.fecha < periodo.fin,
                )
                .scalar_subquery(),
                0,
            ),
        ).where(
            Venta.estado == EstadoVenta.CONFIRMADA,
            Venta.fecha >= periodo.inicio,
            Venta.fecha < periodo.fin,
        )
    ).one()
    credito = _pesos(brutos * Decimal(a_credito) / Decimal(vendido)) if vendido else CERO

    filas = sesion.execute(
        select(CategoriaGasto.nombre, CategoriaGasto.grupo, func.sum(Gasto.valor))
        .join(Gasto, Gasto.categoria_id == CategoriaGasto.id)
        .where(
            Gasto.estado == EstadoGasto.REGISTRADO,
            Gasto.fecha >= periodo.desde,
            Gasto.fecha <= periodo.hasta,
        )
        .group_by(CategoriaGasto.nombre, CategoriaGasto.grupo)
        .order_by(func.sum(Gasto.valor).desc())
    ).all()
    detalle = [
        GastoPorCategoria(categoria=nombre, seccion=SECCIONES[grupo], valor=valor)
        for nombre, grupo, valor in filas
    ]

    def seccion(clave: SeccionGasto) -> Decimal:
        return sum((g.valor for g in detalle if g.seccion is clave), CERO)

    administracion = seccion(SeccionGasto.ADMINISTRACION)
    ventas = seccion(SeccionGasto.VENTAS)
    financieros = seccion(SeccionGasto.FINANCIEROS)
    otros = seccion(SeccionGasto.OTROS)
    operacional = datos.ganancia_bruta - administracion - ventas
    antes_de_impuestos = operacional - financieros - otros
    cierre = _cierre(periodo)
    return EstadoDeResultados(
        mes=etiqueta,
        en_curso=en_curso,
        numero_ventas=datos.numero_ventas,
        clientes=datos.clientes,
        ingresos_brutos=brutos,
        ventas_de_contado=brutos - credito,
        ventas_a_credito=credito,
        devoluciones=devoluciones,
        descuentos=descuentos,
        ingresos_netos=netos,
        costo_de_ventas=datos.costo,
        utilidad_bruta=datos.ganancia_bruta,
        margen_bruto_pct=datos.margen_bruto_pct,
        gastos_de_administracion=administracion,
        gastos_de_ventas=ventas,
        utilidad_operacional=operacional,
        margen_operacional_pct=porcentaje(operacional, netos),
        gastos_financieros=financieros,
        otros_gastos=otros,
        utilidad_antes_de_impuestos=antes_de_impuestos,
        margen_neto_pct=porcentaje(antes_de_impuestos, netos),
        por_cobrar_al_cierre=cartera_al(sesion, cierre),
        por_pagar_al_cierre=pagar.por_pagar_al(sesion, cierre),
        gastos_por_categoria=detalle,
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
    """Punto de equilibrio y ventas objetivo, repartidos por temporada.

    El índice de cada mes se normaliza para que los 12 promedien 1: así la suma de las
    metas del año es exactamente 12 veces la meta de un mes normal. Enero pide menos y
    diciembre más, pero el año completo cubre lo mismo.
    """
    datos = modelo.base(sesion)
    fila = modelo.supuestos(sesion)
    promedio = sum(datos.indices, CERO) / 12
    factores = [i / promedio for i in datos.indices]
    equilibrio, objetivo = datos.punto_de_equilibrio, datos.ventas_objetivo

    proximos = []
    inicio = hoy().replace(day=1)
    for k in range(12):
        mes = sumar_meses(inicio, k)
        factor = factores[mes.month - 1]
        meta = _pesos(objetivo * factor) if objetivo is not None else CERO
        proximos.append(
            MetaDelMes(
                mes=mes.strftime("%Y-%m"),
                indice=datos.indices[mes.month - 1],
                punto_de_equilibrio=_pesos(equilibrio * factor) if equilibrio is not None else CERO,
                ventas_objetivo=meta,
                con_margen_de_seguridad=_pesos(meta * MARGEN_DE_SEGURIDAD),
            )
        )

    revisados = datos.meses[-12:]
    sobre_equilibrio = sobre_objetivo = 0
    for m in revisados:
        factor = factores[int(m.mes[5:]) - 1]
        if equilibrio is not None and m.ventas >= equilibrio * factor:
            sobre_equilibrio += 1
        if objetivo is not None and m.ventas >= objetivo * factor:
            sobre_objetivo += 1
    ultimo = revisados[-1] if revisados else None
    return PuntoDeEquilibrio(
        punto_de_equilibrio=equilibrio,
        ventas_objetivo=objetivo,
        margen_de_seguridad_pct=porcentaje(datos.base_mensual - equilibrio, datos.base_mensual)
        if equilibrio is not None and datos.base_mensual
        else None,
        gastos_del_negocio=datos.gastos_fijos + datos.gastos_fijos_adicionales,
        retiro_y_reinversion=fila.retiro_mensual + fila.reinversion_mensual,
        margen_bruto_pct=datos.margen_bruto_pct,
        ultimo_mes=ultimo.mes if ultimo else None,
        ventas_ultimo_mes=ultimo.ventas if ultimo else None,
        meses_sobre_equilibrio=sobre_equilibrio,
        meses_sobre_objetivo=sobre_objetivo,
        meses_revisados=len(revisados),
        proximos_12=proximos,
    )


# --- Estado de situación financiera -----------------------------------------------


def _suma(valor: Decimal | int | None) -> Decimal:
    return Decimal(valor or 0)


def balance(sesion: Session) -> Balance:
    """Estado de situación financiera a hoy.

    El ERP no registra propiedades, planta y equipo ni obligaciones financieras: esas
    secciones quedan en cero y el patrimonio es la diferencia entre activos y pasivos,
    separada en el resultado del ejercicio y el capital con los resultados acumulados.
    """
    datos = modelo.base(sesion)
    dia = hoy()
    inventario = _suma(
        sesion.scalar(
            select(func.coalesce(func.sum(Lote.cantidad_disponible * Lote.costo_unitario), 0))
        )
    )
    cartera = _suma(
        sesion.scalar(
            select(func.coalesce(func.sum(CuentaPorCobrar.saldo), 0)).where(
                CuentaPorCobrar.estado == EstadoCuenta.PENDIENTE
            )
        )
    )
    anticipos_proveedores = _suma(
        sesion.scalar(select(func.coalesce(func.sum(MovimientoSaldoProveedor.valor), 0)))
    )
    anticipos_clientes = _suma(
        sesion.scalar(select(func.coalesce(func.sum(MovimientoSaldoCliente.valor), 0)))
    )
    caja = datos.caja_hoy or CERO
    corrientes: list[tuple[str, Decimal, list[Subpartida]]] = [
        ("Efectivo y equivalentes al efectivo", caja, []),
        ("Deudores comerciales", cartera, []),
        ("Inventarios", inventario, []),
        ("Anticipos a proveedores", anticipos_proveedores, []),
    ]
    total_ac = sum((v for _, v, _ in corrientes), CERO)
    deudas = pagar.resumen(sesion).por_proveedor
    proveedores = sum((d.saldo for d in deudas), CERO)
    pasivos = [
        (
            "Proveedores",
            proveedores,
            [Subpartida(nombre=d.proveedor, valor=d.saldo) for d in deudas],
        ),
        ("Anticipos de clientes", anticipos_clientes, []),
    ]
    total_pc = sum((v for _, v, _ in pasivos), CERO)
    patrimonio_total = total_ac - total_pc
    ejercicio = estado_de_resultados(
        sesion, Periodo(date(dia.year, 1, 1), dia), str(dia.year), True
    ).utilidad_antes_de_impuestos
    patrimonio: list[tuple[str, Decimal, list[Subpartida]]] = [
        ("Capital y resultados acumulados", patrimonio_total - ejercicio, []),
        ("Resultado del ejercicio", ejercicio, []),
    ]

    def partidas(lista: list[tuple[str, Decimal, list[Subpartida]]]) -> list[Partida]:
        return [
            Partida(
                nombre=n,
                valor=v,
                participacion_pct=porcentaje(v, total_ac),
                detalle=d,
            )
            for n, v, d in lista
            if v or lista is patrimonio
        ]

    return Balance(
        fecha=dia,
        caja_contada=datos.caja_hoy is not None,
        activo_corriente=partidas(corrientes),
        total_activo_corriente=total_ac,
        activo_no_corriente=[],
        total_activo_no_corriente=CERO,
        total_activos=total_ac,
        pasivo_corriente=partidas(pasivos),
        total_pasivo_corriente=total_pc,
        total_pasivos=total_pc,
        patrimonio=partidas(patrimonio),
        total_patrimonio=patrimonio_total,
        capital_de_trabajo=total_ac - total_pc,
        razon_corriente=(total_ac / total_pc).quantize(Decimal("0.01")) if total_pc else None,
        endeudamiento_pct=porcentaje(total_pc, total_ac),
    )


# --- Estado de flujos de efectivo -------------------------------------------------


def _mes_real(sesion: Session, periodo: Periodo, caja_hoy: Decimal | None) -> MesDeCaja:
    f = resultado.flujo_de_caja(sesion, periodo)
    cierre = None
    if caja_hoy is not None:
        despues = Periodo(periodo.hasta + timedelta(days=1), hoy())
        cierre = (
            caja_hoy
            if periodo.hasta >= hoy()
            else caja_hoy - resultado.flujo_de_caja(sesion, despues).neto
        )
    pagos = f.compras_de_contado + f.pagos_a_proveedores
    reembolsos = f.reembolsos_de_proveedores - f.reembolsos_a_clientes
    operacion = f.cobrado_de_contado + f.abonos_de_cartera - pagos - f.gastos + reembolsos
    return MesDeCaja(
        mes=periodo.desde.strftime("%Y-%m"),
        proyectado=False,
        cobros_de_contado=f.cobrado_de_contado,
        cobros_de_cartera=f.abonos_de_cartera,
        pagos_a_proveedores=pagos,
        pagos_de_gastos=f.gastos,
        reembolsos_netos=reembolsos,
        flujo_de_operacion=operacion,
        flujo_de_inversion=CERO,
        flujo_de_financiacion=CERO,
        flujo_neto=f.neto,
        efectivo_al_inicio=cierre - f.neto if cierre is not None else None,
        efectivo_al_cierre=cierre,
    )


def _cartera_esperada(sesion: Session, limites: list[date]) -> tuple[list[Decimal], Decimal]:
    """Reparte la cartera de hoy en los meses proyectados según lo que tarda cada cliente.

    Una deuda se espera el día de la venta más los días que ese cliente suele tardar en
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
    """Los últimos meses reales y los dos siguientes proyectados, por el método directo.

    En lo proyectado:
    - Entra de contado la parte de lo vendido que no se suele vender a crédito, más la
      cartera de hoy según lo que tarda cada cliente. Lo que se venda a crédito en esos
      meses se cobra después.
    - Sale lo que vence con los proveedores, la reposición de lo vendido (de contado ya, a
      crédito al mes siguiente) y los gastos fijos.
    - La reinversión va a actividades de inversión y el retiro a financiación.
    """
    datos = modelo.base(sesion)
    fila = modelo.supuestos(sesion)
    reales = [_mes_real(sesion, p, datos.caja_hoy) for p, _ in _meses_hasta_hoy(meses)]

    proyeccion_base = modelo.proyectar(
        datos,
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

    caja = datos.caja_hoy
    proyectados = []
    costo_anterior = CERO
    for i, mes in enumerate(proyeccion_base):
        costo = mes.costo
        # Lo que se vende se repone: lo de contado sale ya y lo de crédito al mes siguiente
        # (el primer mes, lo de crédito ya está en las cuentas por pagar de hoy)
        reposicion = costo * (1 - a_credito) + (costo_anterior * a_credito if i else CERO)
        contado = _pesos(mes.ventas * (1 - fiado))
        proveedores = _pesos(por_pagar[i] + reposicion)
        operacion = contado + cartera[i] - proveedores - gastos_mes
        neto = operacion - fila.reinversion_mensual - fila.retiro_mensual
        inicial = caja
        if caja is not None:
            caja += neto
        proyectados.append(
            MesDeCaja(
                mes=mes.mes,
                proyectado=True,
                cobros_de_contado=contado,
                cobros_de_cartera=cartera[i],
                pagos_a_proveedores=proveedores,
                pagos_de_gastos=gastos_mes,
                reembolsos_netos=CERO,
                flujo_de_operacion=operacion,
                flujo_de_inversion=-fila.reinversion_mensual,
                flujo_de_financiacion=-fila.retiro_mensual,
                flujo_neto=neto,
                efectivo_al_inicio=inicial,
                efectivo_al_cierre=caja,
            )
        )
        costo_anterior = costo
    return FlujoDeCajaMensual(
        meses=reales + proyectados, cartera_esperada=sum(cartera, CERO), cartera_lenta=lenta
    )
