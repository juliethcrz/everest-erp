"""Qué conviene hacer esta semana (RF-109 a RF-114, RF-119 y RF-120).

Cada recomendación sale de una regla sobre los datos reales, dice el dato que la sustenta
y lleva a la pantalla donde se resuelve. Ninguna cambia nada sola.
"""

import math
import uuid
from collections import defaultdict
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import Date, cast, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from everest_api.core.errores import ErrorDeNegocio
from everest_api.modulos.cartera.modelos import Abono, CuentaPorCobrar, EstadoCuenta, ReciboPago
from everest_api.modulos.catalogo.modelos import Categoria, HistorialPrecio, Producto, Variante
from everest_api.modulos.clientes import metricas, rfm
from everest_api.modulos.compras.modelos import Compra, EstadoCompra
from everest_api.modulos.configuracion.servicio import obtener_empresa
from everest_api.modulos.documentos import servicio as documentos
from everest_api.modulos.documentos.pdf import pesos as pesos_exactos
from everest_api.modulos.estadisticas import productos as estadisticas
from everest_api.modulos.estadisticas.clientes import historias
from everest_api.modulos.estadisticas.esquemas import EstadoRotacion, OrdenProductos
from everest_api.modulos.estadisticas.periodo import NOMBRES_MES, Rango, Vista
from everest_api.modulos.estadisticas.ventas import estacionalidad
from everest_api.modulos.finanzas.resultado import BOGOTA, CERO, Periodo, porcentaje
from everest_api.modulos.inteligencia import servicio as simuladores
from everest_api.modulos.inteligencia.esquemas import (
    CambioDePrecio,
    ClientePorCobrar,
    ClientePorRecuperar,
    EfectoPrecio,
    PerfilDeRiesgo,
    Prioridad,
    Recomendacion,
    TipoRecomendacion,
)
from everest_api.modulos.inventario.modelos import Lote
from everest_api.modulos.tablero.servicio import hoy
from everest_api.modulos.terceros.modelos import Tercero
from everest_api.modulos.ventas.modelos import EstadoVenta, ItemVenta, Venta

UNO = Decimal(1)
# Un cliente con ritmo se está enfriando cuando pasa de 1,5 veces su ritmo (y al menos
# 15 días más); después de 180 días ya se considera perdida y es otra campaña
COMPRAS_PARA_TENER_RITMO = 3
DIAS_PERDIDA = 180
VENTANA_PRECIO = 60
CAIDA_TOLERABLE = Decimal(25)
PUNTOS_CAIDA_MARGEN = Decimal(3)
PUNTOS_BAJO_OBJETIVO = Decimal(2)
PROBABILIDAD_SIN_HISTORIAL = Decimal("0.7")
MORA_MAXIMA_QUE_PESA = 90
CONCENTRACION_CLIENTES = Decimal(35)
CONCENTRACION_PRODUCTOS = Decimal(50)
CONCENTRACION_PROVEEDOR = Decimal(70)
ORDEN_PRIORIDAD = {Prioridad.ALTA: 0, Prioridad.MEDIA: 1, Prioridad.BAJA: 2}


def pesos(valor: Decimal) -> str:
    """Las recomendaciones son estimaciones: se leen en pesos enteros."""
    return pesos_exactos(Decimal(valor).quantize(Decimal(1), ROUND_HALF_UP))


def _rango(desde: datetime, hasta: datetime | None = None) -> Rango:
    fin = (hasta or datetime.now(BOGOTA)).date()
    return Rango(Vista.TODO, Periodo(desde.date(), fin), None, False, "")


# --- Clientes valiosas que se están enfriando (RF-111) ---------------------------


def clientes_por_recuperar(sesion: Session) -> list[ClientePorRecuperar]:
    todas = historias(sesion)
    agregados = metricas.agregados(sesion)
    candidatas = []
    for cliente_id, historia in todas.items():
        ritmo = historia.vuelve_cada
        agregado = agregados.get(cliente_id)
        if ritmo is None or agregado is None or agregado.numero_compras < COMPRAS_PARA_TENER_RITMO:
            continue
        dias = agregado.dias_desde_ultima or 0
        umbral = max(math.ceil(ritmo * 1.5), ritmo + 15)
        if umbral < dias <= DIAS_PERDIDA:
            candidatas.append((cliente_id, ritmo, dias, agregado))
    personas = {
        t.id: t
        for t in sesion.scalars(select(Tercero).where(Tercero.id.in_([c[0] for c in candidatas])))
    }
    salida = []
    for cliente_id, ritmo, dias, agregado in candidatas:
        persona = personas[cliente_id]
        primera, ultima = agregado.primera, agregado.ultima
        meses = max(1, round((ultima - primera).days / 30) + 1) if primera and ultima else 1
        url: str | None = None
        mensaje: str | None = None
        try:
            whatsapp = documentos.whatsapp_reactivacion(sesion, cliente_id)
            url, mensaje = whatsapp.url_whatsapp, whatsapp.mensaje
        except ErrorDeNegocio:
            pass  # sin celular: aparece igual, pero sin el botón de WhatsApp
        salida.append(
            ClientePorRecuperar(
                cliente_id=cliente_id,
                nombre=persona.nombre,
                segmento=rfm.segmentar(dias, agregado.compras_ultimo_anio).value,
                dias_sin_comprar=dias,
                suele_volver_cada=ritmo,
                ha_comprado=agregado.total,
                compra_mensual=(agregado.total / meses).quantize(UNO, ROUND_HALF_UP),
                autoriza_contacto=persona.autoriza_tratamiento_datos,
                url_whatsapp=url,
                mensaje=mensaje,
            )
        )
    salida.sort(key=lambda c: c.compra_mensual, reverse=True)
    return salida


# --- A quién cobrar hoy (RF-114) -------------------------------------------------


def probabilidad_de_pago(sesion: Session, ids: list[uuid.UUID]) -> dict[uuid.UUID, Decimal]:
    """Qué tan probable es que pague a tiempo, según las deudas que ya terminó de pagar.

    La deuda que se está evaluando no cuenta: si contara, toda cliente con algo vencido
    saldría con probabilidad cero. Se suaviza hacia el 70 % (como si tuviera dos deudas
    más de prueba) para que un solo caso no la mande a 0 % o a 100 %.
    """
    ultimo_abono = (
        select(Abono.cuenta_id, func.max(Abono.fecha).label("fecha"))
        .join(ReciboPago, ReciboPago.id == Abono.recibo_id)
        .where(ReciboPago.eliminado_en.is_(None))
        .group_by(Abono.cuenta_id)
        .subquery()
    )
    pagado_el = cast(func.timezone("America/Bogota", ultimo_abono.c.fecha), Date)
    filas = sesion.execute(
        select(
            CuentaPorCobrar.cliente_id,
            func.count(),
            func.count().filter(pagado_el <= CuentaPorCobrar.fecha_vencimiento),
        )
        .join(ultimo_abono, ultimo_abono.c.cuenta_id == CuentaPorCobrar.id)
        .where(
            CuentaPorCobrar.cliente_id.in_(ids),
            CuentaPorCobrar.estado != EstadoCuenta.ANULADA,
            CuentaPorCobrar.saldo == 0,
        )
        .group_by(CuentaPorCobrar.cliente_id)
    ).all()
    previa = 2 * PROBABILIDAD_SIN_HISTORIAL
    return {
        cid: ((a_tiempo + previa) / (pagadas + 2)).quantize(Decimal("0.01"))
        for cid, pagadas, a_tiempo in filas
    }


def cobrar_hoy(sesion: Session) -> list[ClientePorCobrar]:
    """La cartera en el orden en que conviene cobrarla.

    Pesa el saldo, cuánto lleva vencido (hasta 90 días: más allá la mora ya no dice más) y
    qué tan probable es que pague según cómo ha pagado antes.
    """
    dia = hoy()
    cuentas = sesion.execute(
        select(
            CuentaPorCobrar.cliente_id, CuentaPorCobrar.saldo, CuentaPorCobrar.fecha_vencimiento
        ).where(CuentaPorCobrar.estado == EstadoCuenta.PENDIENTE, CuentaPorCobrar.saldo > 0)
    ).all()
    por_cliente: dict[uuid.UUID, list[tuple[Decimal, int]]] = defaultdict(list)
    for cliente_id, saldo, vence in cuentas:
        por_cliente[cliente_id].append((saldo, (dia - vence).days))
    if not por_cliente:
        return []
    ids = list(por_cliente)
    probabilidades = probabilidad_de_pago(sesion, ids)
    nombres = dict(
        sesion.execute(select(Tercero.id, Tercero.nombre).where(Tercero.id.in_(ids))).all()
    )
    salida = []
    for cliente_id, deudas in por_cliente.items():
        saldo = sum((s for s, _ in deudas), CERO)
        vencido = sum((s for s, d in deudas if d > 0), CERO)
        mora = max((d for _, d in deudas), default=0)
        probabilidad = probabilidades.get(cliente_id, PROBABILIDAD_SIN_HISTORIAL)
        peso_mora = 1 + Decimal(min(max(mora, 0), MORA_MAXIMA_QUE_PESA)) / 30
        try:
            url: str | None = documentos.whatsapp_cobro(sesion, cliente_id).url_whatsapp
        except ErrorDeNegocio:
            url = None
        salida.append(
            ClientePorCobrar(
                cliente_id=cliente_id,
                nombre=nombres[cliente_id],
                saldo=saldo,
                vencido=vencido,
                dias_de_mora=max(mora, 0),
                probabilidad_de_pago=probabilidad,
                puntaje=(saldo * peso_mora * probabilidad).quantize(UNO, ROUND_HALF_UP),
                url_whatsapp=url,
            )
        )
    salida.sort(key=lambda c: c.puntaje, reverse=True)
    return salida


# --- Qué pasó cuando cambió un precio (indicador 22) -----------------------------


def _efecto(cambio: Decimal, volumen: Decimal | None) -> EfectoPrecio:
    if volumen is None:
        return EfectoPrecio.SIN_EFECTO
    if cambio > 0:
        if volumen >= 0:
            return EfectoPrecio.MARGEN_SIN_APROVECHAR
        return (
            EfectoPrecio.SIN_EFECTO
            if volumen >= -CAIDA_TOLERABLE
            else EfectoPrecio.CAIDA_DE_VOLUMEN
        )
    if volumen > CAIDA_TOLERABLE:
        return EfectoPrecio.REDUCCION_EFECTIVA
    return EfectoPrecio.REDUCCION_SIN_EFECTO


def cambios_de_precio(sesion: Session) -> list[CambioDePrecio]:
    """Unidades al mes en los 60 días antes y los 60 después de cada cambio del último año.

    Solo se miran cambios con 60 días completos después: antes no se sabe qué pasó.
    """
    ahora = datetime.now(BOGOTA)
    ventana = timedelta(days=VENTANA_PRECIO)
    cambios = sesion.execute(
        select(HistorialPrecio, Variante.sku, Producto.nombre)
        .join(Variante, Variante.id == HistorialPrecio.variante_id)
        .join(Producto, Producto.id == Variante.producto_id)
        .where(
            HistorialPrecio.precio_anterior.is_not(None),
            HistorialPrecio.fecha >= ahora - timedelta(days=365),
            HistorialPrecio.fecha <= ahora - ventana,
        )
        .order_by(HistorialPrecio.fecha.desc())
    ).all()

    def unidades(variante_id: uuid.UUID, desde: datetime, hasta: datetime) -> Decimal:
        total = sesion.scalar(
            select(func.coalesce(func.sum(ItemVenta.cantidad), 0))
            .join(Venta, Venta.id == ItemVenta.venta_id)
            .where(
                Venta.estado == EstadoVenta.CONFIRMADA,
                ItemVenta.variante_id == variante_id,
                Venta.fecha >= desde,
                Venta.fecha < hasta,
            )
        )
        return Decimal(total or 0) / 2  # 60 días son dos meses

    salida = []
    for cambio, sku, nombre in cambios:
        anterior = cambio.precio_anterior or CERO
        if not anterior:
            continue
        antes = unidades(cambio.variante_id, cambio.fecha - ventana, cambio.fecha)
        despues = unidades(cambio.variante_id, cambio.fecha, cambio.fecha + ventana)
        cambio_pct = (100 * (cambio.precio_nuevo - anterior) / anterior).quantize(Decimal("0.1"))
        volumen = (100 * (despues - antes) / antes).quantize(Decimal("0.1")) if antes else None
        salida.append(
            CambioDePrecio(
                variante_id=cambio.variante_id,
                sku=sku,
                nombre=nombre,
                fecha=cambio.fecha.astimezone(BOGOTA).date(),
                precio_anterior=anterior,
                precio_nuevo=cambio.precio_nuevo,
                cambio_pct=cambio_pct,
                unidades_mes_antes=antes,
                unidades_mes_despues=despues,
                volumen_pct=volumen,
                efecto=_efecto(cambio_pct, volumen),
            )
        )
    return salida


# --- Las reglas del panel --------------------------------------------------------


def _cobrar(sesion: Session) -> list[Recomendacion]:
    lista = [c for c in cobrar_hoy(sesion) if c.vencido > 0]
    if not lista:
        return []
    vencido = sum((c.vencido for c in lista), CERO)
    primera = lista[0]
    return [
        Recomendacion(
            tipo=TipoRecomendacion.COBRAR,
            prioridad=Prioridad.ALTA,
            titulo=f"Cartera vencida: {len(lista)} clientes con saldo en mora",
            dato=f"{pesos(vencido)} vencidos. Prioridad: {primera.nombre}, "
            f"{pesos(primera.vencido)} con {primera.dias_de_mora} días de mora.",
            impacto=vencido,
            accion="Ver gestión de cobro",
            enlace="/inteligencia?seccion=cobro",
        )
    ]


def _recuperar(sesion: Session) -> list[Recomendacion]:
    lista = clientes_por_recuperar(sesion)
    if not lista:
        return []
    al_mes = sum((c.compra_mensual for c in lista), CERO)
    return [
        Recomendacion(
            tipo=TipoRecomendacion.CLIENTES_POR_RECUPERAR,
            prioridad=Prioridad.ALTA,
            titulo=f"{len(lista)} clientes superaron su frecuencia habitual de compra",
            dato=f"Compra mensual conjunta: {pesos(al_mes)}. Superaron su frecuencia habitual "
            "de compra: es el momento oportuno para contactarlos.",
            impacto=al_mes,
            accion="Ver clientes inactivos",
            enlace="/inteligencia?seccion=inactivos",
        )
    ]


def _pedir_antes_del_pico(sesion: Session) -> list[Recomendacion]:
    datos = estacionalidad(sesion)
    if not datos.confiable:
        return []
    este_mes, siguiente = hoy().month, hoy().month % 12 + 1
    return [
        Recomendacion(
            tipo=TipoRecomendacion.PEDIR_ANTES_DEL_PICO,
            prioridad=Prioridad.ALTA,
            titulo=f"Reposición de {c.categoria.lower()} antes de {NOMBRES_MES[c.mes_pico - 1]}",
            dato=f"{NOMBRES_MES[c.mes_pico - 1].capitalize()} es su temporada alta: los pedidos "
            "esté pedido ahora llega tarde.",
            impacto=None,
            accion="Ver sugerencias de compra",
            enlace="/compras?vista=pedir",
        )
        for c in datos.categorias
        if c.pedir_en in (este_mes, siguiente)
    ]


def _estancados(sesion: Session) -> list[Recomendacion]:
    quietos = [
        p
        for p in estadisticas.inventario(sesion).productos
        if p.estado == EstadoRotacion.SIN_ROTACION and p.inventario_inmovilizado > 0
    ]
    salida = []
    for p in quietos[:3]:
        if p.dias_de_inventario is None:
            # Nadie lo compró en 90 días: coincide con la pestaña «Sin ventas» del inventario.
            titulo = f"Liquidar {p.nombre}"
            dato = f"{pesos(p.inventario_inmovilizado)} en existencias sin ventas en 90 días."
            enlace = "/inventario?estado=SIN_VENTAS"
        else:
            # Se vende, pero tan despacio que la existencia supera la cobertura sana.
            titulo = f"Reducir existencias de {p.nombre}"
            dato = (
                f"{pesos(p.inventario_inmovilizado)} en lotes con más de 90 días en bodega. "
                f"Al ritmo de venta actual, la existencia cubre {p.dias_de_inventario} días."
            )
            enlace = f"/inventario?buscar={p.nombre}"
        salida.append(
            Recomendacion(
                tipo=TipoRecomendacion.PRODUCTO_ESTANCADO,
                prioridad=Prioridad.MEDIA,
                titulo=titulo,
                dato=dato,
                impacto=p.inventario_inmovilizado,
                accion="Ver en inventario",
                enlace=enlace,
            )
        )
    return salida


def _caida_de_margen(sesion: Session) -> list[Recomendacion]:
    """El margen de los últimos 30 días contra los 90 anteriores, por categoría."""
    ahora = datetime.now(BOGOTA)
    reciente = {
        c.categoria: c
        for c in estadisticas.productos(
            sesion, _rango(ahora - timedelta(days=29)), OrdenProductos.VENTAS, 1
        ).categorias
    }
    antes = {
        c.categoria: c
        for c in estadisticas.productos(
            sesion,
            _rango(ahora - timedelta(days=119), ahora - timedelta(days=30)),
            OrdenProductos.VENTAS,
            1,
        ).categorias
    }
    salida = []
    for nombre, actual in reciente.items():
        previo = antes.get(nombre)
        if previo is None or previo.margen_pct - actual.margen_pct < PUNTOS_CAIDA_MARGEN:
            continue
        salida.append(
            Recomendacion(
                tipo=TipoRecomendacion.CAIDA_DE_MARGEN,
                prioridad=Prioridad.MEDIA,
                titulo=f"Caída del margen en {nombre.lower()}",
                dato=f"Pasó de {previo.margen_pct} % a {actual.margen_pct} % en el último "
                "mes. Revisar descuentos y costos de compra.",
                impacto=None,
                accion="Ver productos",
                enlace="/estadisticas?seccion=productos",
            )
        )
    return salida


def _ajustes_de_precio(sesion: Session) -> list[Recomendacion]:
    """Productos cuyo último costo de compra dejó el margen bajo el objetivo (RF-113)."""
    objetivo = obtener_empresa(sesion).margen_objetivo_pct
    ultimo_costo = (
        select(Lote.variante_id, Lote.costo_unitario)
        .order_by(Lote.variante_id, Lote.fecha_entrada.desc())
        .ext(distinct_on(Lote.variante_id))
        .subquery()
    )
    filas = sesion.execute(
        select(
            Variante.id,
            Variante.sku,
            Producto.nombre,
            Variante.precio_venta,
            Producto.iva_pct,
            ultimo_costo.c.costo_unitario,
        )
        .join(Producto, Producto.id == Variante.producto_id)
        .join(ultimo_costo, ultimo_costo.c.variante_id == Variante.id)
        .where(Variante.activo.is_(True), Variante.precio_venta > 0)
    ).all()
    bajos = []
    for _, sku, nombre, precio, iva, costo in filas:
        sin_iva = precio * 100 / (100 + iva)
        margen = 100 * (sin_iva - costo) / sin_iva
        if margen < objetivo - PUNTOS_BAJO_OBJETIVO:
            sugerido = Decimal(
                math.ceil(costo / (1 - objetivo / 100) * (1 + iva / 100) / 1000) * 1000
            )
            bajos.append((objetivo - margen, sku, nombre, precio, margen, sugerido))
    bajos.sort(reverse=True)
    return [
        Recomendacion(
            tipo=TipoRecomendacion.AJUSTE_DE_PRECIO,
            prioridad=Prioridad.MEDIA,
            titulo=f"Revisar el precio de {nombre} ({sku})",
            dato=f"Con el último costo el margen es {margen.quantize(Decimal('0.1'))} %, por "
            "debajo del "
            f"objetivo de {objetivo} %. Precio sugerido: {pesos(sugerido)} "
            f"(actual: {pesos(precio)}).",
            impacto=None,
            accion="Ir al producto",
            enlace=f"/inventario?buscar={sku}",
        )
        for _, sku, nombre, precio, margen, sugerido in bajos[:3]
    ]


def _efecto_de_precios(sesion: Session) -> list[Recomendacion]:
    salida = []
    vistos: set[str] = set()
    for c in cambios_de_precio(sesion):
        if c.nombre in vistos:
            continue  # una sola lectura por producto: la del cambio más reciente
        vistos.add(c.nombre)
        if c.efecto == EfectoPrecio.MARGEN_SIN_APROVECHAR:
            salida.append(
                Recomendacion(
                    tipo=TipoRecomendacion.ESPACIO_PARA_SUBIR,
                    prioridad=Prioridad.BAJA,
                    titulo=f"Margen de aumento en {c.nombre} ({c.sku})",
                    dato=f"Tras un aumento de {c.cambio_pct} %, el volumen pasó de "
                    f"{c.unidades_mes_antes} "
                    f"a {c.unidades_mes_despues} unidades al mes: demanda poco sensible al precio.",
                    impacto=None,
                    accion="Ir al producto",
                    enlace=f"/inventario?buscar={c.sku}",
                )
            )
        elif c.efecto == EfectoPrecio.CAIDA_DE_VOLUMEN:
            salida.append(
                Recomendacion(
                    tipo=TipoRecomendacion.PRECIO_DEMASIADO_ALTO,
                    prioridad=Prioridad.MEDIA,
                    titulo=f"Caída de volumen en {c.nombre} ({c.sku}) tras el aumento",
                    dato=f"Aumento de {c.cambio_pct} % con una caída de volumen de "
                    f"{abs(c.volumen_pct or 0)} %: demanda sensible al precio.",
                    impacto=None,
                    accion="Ir al producto",
                    enlace=f"/inventario?buscar={c.sku}",
                )
            )
    return salida


def _cupos(sesion: Session) -> list[Recomendacion]:
    """Cupos asignados que su forma de pagar no respalda (RF-119)."""
    revisar = [
        c
        for c in simuladores.cupos(sesion, PerfilDeRiesgo.MODERADO)
        if c.cupo_actual > 0 and (c.en_mora or c.cupo_actual > c.cupo_sugerido * Decimal("1.5"))
    ]
    if not revisar:
        return []
    nombres = ", ".join(c.nombre for c in revisar[:3])
    return [
        Recomendacion(
            tipo=TipoRecomendacion.REVISAR_CUPO,
            prioridad=Prioridad.MEDIA,
            titulo=f"Cupos de crédito por revisar: {len(revisar)} clientes",
            dato=f"{nombres}: el cupo asignado supera lo que respalda su comportamiento de pago.",
            impacto=sum((c.cupo_actual - c.cupo_sugerido for c in revisar), CERO),
            accion="Ver cupos sugeridos",
            enlace="/inteligencia?simulador=cupos",
        )
    ]


def _concentracion(sesion: Session) -> list[Recomendacion]:
    """Pocas clientes, productos o proveedores con demasiado peso (RF-120)."""
    hace_un_anio = datetime.now(BOGOTA) - timedelta(days=365)
    salida = []

    por_cliente = sorted(
        (
            sum((v for d, v in h.compras if d >= hace_un_anio.date()), CERO)
            for h in historias(sesion).values()
        ),
        reverse=True,
    )
    total = sum(por_cliente, CERO)
    top = porcentaje(sum(por_cliente[:4], CERO), total)
    if len(por_cliente) > 4 and top >= CONCENTRACION_CLIENTES:
        salida.append(
            Recomendacion(
                tipo=TipoRecomendacion.CONCENTRACION,
                prioridad=Prioridad.BAJA,
                titulo="Concentración de ventas en pocos clientes",
                dato=f"4 clientes generan el {top} % de las ventas del año.",
                impacto=None,
                accion="Ver clientes",
                enlace="/estadisticas?seccion=clientes",
            )
        )

    productos = estadisticas.productos(sesion, _rango(hace_un_anio), OrdenProductos.VENTAS, 50)
    if len(productos.productos) > 3:
        top_productos = sum((p.participacion_ventas_pct for p in productos.productos[:3]), CERO)
        if top_productos >= CONCENTRACION_PRODUCTOS:
            salida.append(
                Recomendacion(
                    tipo=TipoRecomendacion.CONCENTRACION,
                    prioridad=Prioridad.BAJA,
                    titulo="Concentración de ventas en tres productos",
                    dato=f"{', '.join(p.nombre for p in productos.productos[:3])} generan el "
                    f"{top_productos} % de las ventas del año.",
                    impacto=None,
                    accion="Ver productos",
                    enlace="/estadisticas?seccion=productos",
                )
            )

    compras = sesion.execute(
        select(Tercero.nombre, func.sum(Compra.subtotal))
        .join(Tercero, Tercero.id == Compra.proveedor_id)
        .where(Compra.estado == EstadoCompra.REGISTRADA, Compra.fecha >= hace_un_anio)
        .group_by(Tercero.nombre)
        .order_by(func.sum(Compra.subtotal).desc())
    ).all()
    total_compras = sum((c[1] for c in compras), CERO)
    if len(compras) > 1:
        peso = porcentaje(compras[0][1], total_compras)
        if peso >= CONCENTRACION_PROVEEDOR:
            salida.append(
                Recomendacion(
                    tipo=TipoRecomendacion.CONCENTRACION,
                    prioridad=Prioridad.BAJA,
                    titulo=f"Concentración de compras en {compras[0][0]}",
                    dato=f"{peso} % de las compras del año. Un retraso en sus entregas "
                    "compromete el abastecimiento.",
                    impacto=None,
                    accion="Comparar proveedores",
                    enlace="/inteligencia?simulador=proveedor",
                )
            )
    return salida


def _datos_incompletos(sesion: Session) -> list[Recomendacion]:
    """Lo que daña los análisis sin que se note (RF-112)."""
    hace_un_anio = datetime.now(BOGOTA) - timedelta(days=365)
    revisiones = [
        (
            sesion.scalar(
                select(func.count()).where(
                    Tercero.es_cliente.is_(True),
                    Tercero.activo.is_(True),
                    Tercero.municipio_codigo.is_(None),
                )
            ),
            "clientes sin municipio",
            "Quedan fuera del mapa y del análisis territorial.",
            "/clientes?sin_municipio=true",
        ),
        (
            sesion.scalar(
                select(func.count()).where(Variante.activo.is_(True), Variante.stock_minimo == 0)
            ),
            "productos sin stock mínimo",
            "Sin stock mínimo, el sistema no genera alertas de reposición.",
            "/inventario?sin_minimo=true",
        ),
        (
            sesion.scalar(
                select(func.count()).where(
                    Venta.estado == EstadoVenta.CONFIRMADA,
                    Venta.costo_total == 0,
                    Venta.fecha >= hace_un_anio,
                )
            ),
            "ventas sin costo",
            "Distorsionan el margen: esas ventas figuran con utilidad del 100 %.",
            "/ventas?sin_costo=true",
        ),
        (
            sesion.scalar(
                select(func.count()).where(
                    Categoria.activo.is_(True),
                    ~select(Producto.id)
                    .where(Producto.categoria_id == Categoria.id, Producto.activo.is_(True))
                    .exists(),
                )
            ),
            "categorías vacías",
            "Aparecen en filtros y estadísticas sin productos asociados.",
            "/catalogo/categorias",
        ),
    ]
    return [
        Recomendacion(
            tipo=TipoRecomendacion.DATOS_INCOMPLETOS,
            prioridad=Prioridad.BAJA,
            titulo=f"Completar {n} {que}",
            dato=por_que,
            impacto=None,
            accion="Corregir",
            enlace=enlace,
        )
        for n, que, por_que, enlace in revisiones
        if n
    ]


REGLAS = [
    _cobrar,
    _recuperar,
    _pedir_antes_del_pico,
    _caida_de_margen,
    _ajustes_de_precio,
    _efecto_de_precios,
    _estancados,
    _cupos,
    _concentracion,
    _datos_incompletos,
]


def recomendaciones(sesion: Session) -> list[Recomendacion]:
    """Todas las reglas, de lo más urgente a lo menos, y dentro de cada nivel por plata."""
    salida = [r for regla in REGLAS for r in regla(sesion)]
    salida.sort(key=lambda r: (ORDEN_PRIORIDAD[r.prioridad], -(r.impacto or 0)))
    return salida
