"""Alertas inteligentes: lo que requiere acción hoy (RF-059, RF-109 a RF-112).

Cada alerta dice qué pasa, con el dato que la sustenta, y a qué pantalla ir a resolverla.
Son reglas sobre los datos reales del negocio, no adivinanzas: si algo no se puede
sustentar con un número, no se alerta.
"""

from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from everest_api.modulos.cartera import servicio as cartera
from everest_api.modulos.cartera.modelos import CuentaPorCobrar, ReciboPago
from everest_api.modulos.catalogo.modelos import Categoria, Producto, Variante
from everest_api.modulos.clientes import metricas
from everest_api.modulos.compras.modelos import Compra, EstadoCompra
from everest_api.modulos.finanzas.resultado import BOGOTA, porcentaje
from everest_api.modulos.gastos import servicio as gastos
from everest_api.modulos.inventario.modelos import Lote
from everest_api.modulos.tablero.esquemas import Actividad, Alerta, Severidad
from everest_api.modulos.tablero.servicio import hoy, meta_del_mes
from everest_api.modulos.terceros.modelos import Tercero
from everest_api.modulos.ventas.modelos import EstadoVenta, ItemVenta, Venta

COMPRAS_PARA_SER_HABITUAL = 3
HOLGURA_DORMIDO = Decimal("1.5")
PUNTOS_OPORTUNIDAD = 10


def _pesos(valor: Decimal) -> str:
    return f"${valor:,.0f}".replace(",", ".")


def _cartera_vencida(sesion: Session, dia: date) -> Alerta | None:
    cuentas, saldo, mas_antigua = sesion.execute(
        select(
            func.count(),
            func.coalesce(func.sum(CuentaPorCobrar.saldo), 0),
            func.min(CuentaPorCobrar.fecha_vencimiento),
        ).where(cartera.PENDIENTE, CuentaPorCobrar.fecha_vencimiento < dia)
    ).one()
    if not cuentas:
        return None
    return Alerta(
        tipo="CARTERA_VENCIDA",
        severidad=Severidad.CRITICA,
        titulo="Cartera vencida",
        detalle=f"{_pesos(saldo)} en {cuentas} cuentas. "
        f"La más antigua, {(dia - mas_antigua).days} días.",
        accion="Cobrar",
        enlace="/cartera?solo_en_mora=true",
    )


def _agotados(sesion: Session) -> Alerta | None:
    """Agotados que se vendieron en la última semana: cada día sin stock es venta perdida."""
    hace_una_semana = datetime.now(BOGOTA) - timedelta(days=7)
    vendidos = (
        select(ItemVenta.variante_id)
        .join(Venta)
        .where(Venta.estado == EstadoVenta.CONFIRMADA, Venta.fecha >= hace_una_semana)
    )
    con_stock = (
        select(Lote.variante_id)
        .group_by(Lote.variante_id)
        .having(func.sum(Lote.cantidad_disponible) > 0)
    )
    agotados = sesion.scalar(
        select(func.count()).where(Variante.id.in_(vendidos), Variante.id.not_in(con_stock))
    )
    if not agotados:
        return None
    return Alerta(
        tipo="STOCK_AGOTADO",
        severidad=Severidad.CRITICA,
        titulo="Stock agotado",
        detalle=f"{agotados} productos con ventas la semana pasada están sin existencias.",
        accion="Pedir",
        enlace="/compras?vista=sugerencias",
    )


def _meta_en_riesgo(sesion: Session, dia: date) -> Alerta | None:
    meta = meta_del_mes(sesion, dia)
    necesario = meta.ritmo_necesario_diario
    if not meta.falta or not necesario or meta.ritmo_actual_diario >= necesario:
        return None
    return Alerta(
        tipo="META_EN_RIESGO",
        severidad=Severidad.ATENCION,
        titulo="Meta en riesgo",
        detalle=f"Faltan {_pesos(meta.falta)} en {meta.dias_restantes} días: se requieren "
        f"{_pesos(necesario)} diarios y el ritmo actual es {_pesos(meta.ritmo_actual_diario)}.",
        accion="Ver ventas",
        enlace="/ventas",
    )


def _cliente_dormido(sesion: Session) -> Alerta | None:
    """Un cliente habitual que ya superó su intervalo de compra (RF-111)."""
    dormidos = []
    for cliente_id, agregado in metricas.agregados(sesion).items():
        if agregado.numero_compras < COMPRAS_PARA_SER_HABITUAL:
            continue
        assert agregado.primera and agregado.ultima
        habitual = Decimal((agregado.ultima - agregado.primera).days) / (
            agregado.numero_compras - 1
        )
        dias = agregado.dias_desde_ultima or 0
        if habitual and dias > max(habitual * HOLGURA_DORMIDO, Decimal(30)):
            dormidos.append((agregado.total, dias, round(habitual), cliente_id))
    if not dormidos:
        return None
    _, dias_dormido, cada, cliente_id = max(dormidos)
    nombre = sesion.scalar(select(Tercero.nombre).where(Tercero.id == cliente_id))
    otros = (
        f" {len(dormidos) - 1} clientes adicionales en la misma situación."
        if len(dormidos) > 1
        else ""
    )
    return Alerta(
        tipo="CLIENTE_DORMIDO",
        severidad=Severidad.ATENCION,
        titulo="Cliente inactivo",
        detalle=f"{nombre}: {dias_dormido} días sin compras; frecuencia habitual: cada {cada} "
        f"días.{otros}",
        accion="Contactar",
        enlace=f"/clientes/{cliente_id}",
    )


def _gastos_fijos_pendientes(sesion: Session) -> Alerta | None:
    fijos = gastos.fijos_del_mes(sesion, gastos.mes_actual())
    pendientes = [f.descripcion for f in fijos if f.pendiente]
    if not pendientes:
        return None
    return Alerta(
        tipo="GASTO_FIJO_PENDIENTE",
        severidad=Severidad.ATENCION,
        titulo="Gasto fijo sin registrar",
        detalle=f"Falta {', '.join(pendientes)}: la utilidad del mes aparece sobrestimada.",
        accion="Registrar",
        enlace="/gastos?vista=fijos",
    )


def _clientes_sin_municipio(sesion: Session) -> Alerta | None:
    """Datos incompletos que dañan los análisis (RF-112)."""
    faltan = sesion.scalar(
        select(func.count()).where(
            Tercero.es_cliente.is_(True),
            Tercero.activo.is_(True),
            Tercero.municipio_codigo.is_(None),
        )
    )
    if not faltan:
        return None
    return Alerta(
        tipo="DATOS_INCOMPLETOS",
        severidad=Severidad.ATENCION,
        titulo="Clientes sin municipio",
        detalle=(
            "1 cliente sin municipio queda fuera del mapa."
            if faltan == 1
            else f"{faltan} clientes sin municipio quedan fuera del mapa."
        ),
        accion="Completar",
        enlace="/clientes?sin_municipio=true",
    )


def generar(sesion: Session, ver_costos: bool) -> list[Alerta]:
    """Las alertas en orden de urgencia. Las que revelan costos o gastos, solo con permiso."""
    dia = hoy()
    candidatas = [
        _cartera_vencida(sesion, dia),
        _agotados(sesion),
        _meta_en_riesgo(sesion, dia),
        _cliente_dormido(sesion),
        _clientes_sin_municipio(sesion),
    ]
    if ver_costos:
        candidatas += [_gastos_fijos_pendientes(sesion), _oportunidad(sesion)]
    orden = list(Severidad)
    return sorted((a for a in candidatas if a), key=lambda a: orden.index(a.severidad))


def _oportunidad(sesion: Session) -> Alerta | None:
    """Una categoría que deja mucho más margen del que pesa en ventas (RF-117)."""
    desde = datetime.now(BOGOTA) - timedelta(days=90)
    ganancia = ItemVenta.total - ItemVenta.iva_valor - ItemVenta.costo_total
    filas = sesion.execute(
        select(Categoria.nombre, func.sum(ItemVenta.total), func.sum(ganancia))
        .select_from(ItemVenta)
        .join(Venta, Venta.id == ItemVenta.venta_id)
        .join(Variante, Variante.id == ItemVenta.variante_id)
        .join(Producto, Producto.id == Variante.producto_id)
        .join(Categoria, Categoria.id == Producto.categoria_id)
        .where(Venta.estado == EstadoVenta.CONFIRMADA, Venta.fecha >= desde)
        .group_by(Categoria.nombre)
    ).all()
    ventas = sum((f[1] for f in filas), Decimal(0))
    margen = sum((f[2] for f in filas), Decimal(0))
    if not ventas or not margen or len(filas) < 2:
        return None
    mejor = max(filas, key=lambda f: f[2] / margen - f[1] / ventas)
    peso_margen, peso_ventas = porcentaje(mejor[2], margen), porcentaje(mejor[1], ventas)
    if peso_margen - peso_ventas < PUNTOS_OPORTUNIDAD:
        return None
    return Alerta(
        tipo="OPORTUNIDAD",
        severidad=Severidad.OPORTUNIDAD,
        titulo="Oportunidad",
        detalle=(
            f"{mejor[0]} aporta el {peso_margen:.0f}% del margen con el {peso_ventas:.0f}% de las "
            "ventas. Ampliar su exhibición ofrece el mayor retorno."
        ),
        accion="Analizar",
        enlace="/estadisticas",
    )


def actividad(sesion: Session, limite: int) -> list[Actividad]:
    """Lo último que pasó en el negocio: ventas, abonos y mercancía recibida."""
    ventas = sesion.execute(
        select(Venta.fecha, Venta.numero, Venta.cliente_nombre, Venta.total, Venta.forma_pago)
        .where(Venta.estado == EstadoVenta.CONFIRMADA)
        .order_by(Venta.fecha.desc())
        .limit(limite)
    ).all()
    abonos = sesion.execute(
        select(
            ReciboPago.fecha,
            ReciboPago.numero,
            Tercero.nombre,
            ReciboPago.valor,
            ReciboPago.medio_pago,
        )
        .join(Tercero, Tercero.id == ReciboPago.cliente_id)
        .where(ReciboPago.eliminado_en.is_(None))
        .order_by(ReciboPago.fecha.desc())
        .limit(limite)
    ).all()
    recepciones = sesion.execute(
        select(Compra.fecha, Compra.numero, Tercero.nombre, Compra.total)
        .join(Tercero, Tercero.id == Compra.proveedor_id)
        .where(Compra.estado == EstadoCompra.REGISTRADA)
        .order_by(Compra.fecha.desc())
        .limit(limite)
    ).all()
    eventos = [
        Actividad(
            tipo="VENTA",
            fecha=f,
            documento=n,
            descripcion=f"Venta a {c}" + (" a crédito" if forma == "CREDITO" else ""),
            valor=v,
        )
        for f, n, c, v, forma in ventas
    ]
    eventos += [
        Actividad(
            tipo="ABONO", fecha=f, documento=n, descripcion=f"Abono de {c} por {m.lower()}", valor=v
        )
        for f, n, c, v, m in abonos
    ]
    eventos += [
        Actividad(tipo="RECEPCION", fecha=f, documento=n, descripcion=f"Mercancía de {p}", valor=-v)
        for f, n, p, v in recepciones
    ]
    return sorted(eventos, key=lambda e: e.fecha, reverse=True)[:limite]
