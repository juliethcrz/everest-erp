"""Los once informes del mes (pantalla 12).

Cada uno es una consulta que llena un Informe. Las cifras financieras no se recalculan
aquí: salen de las mismas funciones que usan Proyecciones, el Tablero y Estadísticas.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from everest_api.modulos.cartera.modelos import CuentaPorCobrar, EstadoCuenta
from everest_api.modulos.catalogo.modelos import Categoria, Producto, Variante
from everest_api.modulos.compras.modelos import (
    Compra,
    CuentaPorPagar,
    EstadoCuentaPorPagar,
)
from everest_api.modulos.estadisticas import clientes
from everest_api.modulos.estadisticas.esquemas import OrdenClientes
from everest_api.modulos.finanzas import resultado
from everest_api.modulos.finanzas.resultado import Periodo
from everest_api.modulos.gastos.modelos import CategoriaGasto, Gasto
from everest_api.modulos.inventario.modelos import Lote, Movimiento
from everest_api.modulos.nucleo.modelos import RegistroAuditoria
from everest_api.modulos.proyecciones import estados
from everest_api.modulos.proyecciones.esquemas import SeccionGasto
from everest_api.modulos.reportes.informe import Columna, Hoja, Informe, Tipo
from everest_api.modulos.tablero.servicio import hoy
from everest_api.modulos.terceros.modelos import Tercero
from everest_api.modulos.ventas.modelos import Venta

P, E, T, PCT, F, FH = (
    Tipo.PESOS,
    Tipo.ENTERO,
    Tipo.TEXTO,
    Tipo.PORCENTAJE,
    Tipo.FECHA,
    Tipo.FECHA_HORA,
)
TRAMOS_MORA = [(0, "Al día"), (30, "1 a 30 días"), (60, "31 a 60 días"), (90, "61 a 90 días")]
MAS_DE_90 = "Más de 90 días"

SECCION_GASTO = {
    SeccionGasto.ADMINISTRACION: "Administración",
    SeccionGasto.VENTAS: "Ventas",
    SeccionGasto.FINANCIEROS: "Financieros",
    SeccionGasto.OTROS: "Otros",
}


class Formato(StrEnum):
    PDF = "PDF"
    EXCEL = "EXCEL"


@dataclass(frozen=True)
class Contexto:
    periodo: Periodo
    etiqueta: str  # «Noviembre de 2026»
    mes: str  # «2026-11»
    en_curso: bool


type Constructor = Callable[[Session, Contexto], Informe]


@dataclass(frozen=True)
class Definicion:
    codigo: str
    prefijo: str
    nombre: str
    descripcion: str
    formato_del_paquete: Formato
    en_el_paquete: bool
    construir: Constructor


def _codigo(prefijo: str, contexto: Contexto) -> str:
    return f"{prefijo}-{contexto.mes}"


def _corte(contexto: Contexto) -> str:
    return f"Corte al {hoy():%d/%m/%Y}: muestra el estado de hoy, no el del cierre del mes."


# --- Financieros -------------------------------------------------------------------


def estado_de_resultados(sesion: Session, c: Contexto) -> Informe:
    er = estados.estado_de_resultados(sesion, c.periodo, c.mes, c.en_curso)
    return Informe(
        codigo=_codigo("ER", c),
        titulo="Estado de resultados",
        periodo=c.etiqueta,
        resumen=[
            ("Ingresos de actividades ordinarias", er.ingresos_brutos, P),
            ("(−) Devoluciones en ventas", er.devoluciones, P),
            ("(−) Descuentos comerciales", er.descuentos, P),
            ("Ingresos netos", er.ingresos_netos, P),
            ("(−) Costo de ventas (PEPS, con flete)", er.costo_de_ventas, P),
            ("Utilidad bruta", er.utilidad_bruta, P),
            ("Margen bruto", er.margen_bruto_pct, PCT),
            ("(−) Gastos de administración", er.gastos_de_administracion, P),
            ("(−) Gastos de ventas", er.gastos_de_ventas, P),
            ("Utilidad operacional", er.utilidad_operacional, P),
            ("Margen operacional", er.margen_operacional_pct, PCT),
            ("(−) Gastos financieros", er.gastos_financieros, P),
            ("(−) Otros gastos", er.otros_gastos, P),
            ("Utilidad antes de impuestos", er.utilidad_antes_de_impuestos, P),
            ("Margen neto", er.margen_neto_pct, PCT),
            ("Cuentas por cobrar al cierre", er.por_cobrar_al_cierre, P),
            ("Cuentas por pagar al cierre", er.por_pagar_al_cierre, P),
        ],
        hojas=[
            Hoja(
                "Gastos por categoría",
                [
                    Columna("Categoría", ancho=4),
                    Columna("Sección", ancho=3),
                    Columna("Valor", P, 2, sumar=True),
                ],
                [[g.categoria, SECCION_GASTO[g.seccion], g.valor] for g in er.gastos_por_categoria],
            )
        ],
        nota="Cifras sin IVA. Las devoluciones restan en el mes en que ocurren.",
    )


def flujo_de_caja(sesion: Session, c: Contexto) -> Informe:
    f = resultado.flujo_de_caja(sesion, c.periodo)
    pagos = f.compras_de_contado + f.pagos_a_proveedores
    reembolsos = f.reembolsos_de_proveedores - f.reembolsos_a_clientes
    return Informe(
        codigo=_codigo("FC", c),
        titulo="Estado de flujos de efectivo",
        periodo=c.etiqueta,
        resumen=[
            ("(+) Cobros por ventas de contado", f.cobrado_de_contado, P),
            ("(+) Cobros de cartera", f.abonos_de_cartera, P),
            ("(−) Pagos a proveedores", pagos, P),
            ("(−) Pagos de gastos operacionales", f.gastos, P),
            ("(±) Reembolsos netos", reembolsos, P),
            ("Flujo de actividades de operación", f.neto, P),
            ("Actividades de inversión", Decimal(0), P),
            ("Actividades de financiación", Decimal(0), P),
            ("Variación neta del efectivo", f.neto, P),
        ],
        hojas=[
            Hoja(
                "Detalle de pagos a proveedores",
                [Columna("Concepto", ancho=4), Columna("Valor", P, 2, sumar=True)],
                [
                    ["Compras de contado", f.compras_de_contado],
                    ["Pagos de cuentas por pagar", f.pagos_a_proveedores],
                ],
            )
        ],
        nota="Método directo (NIIF para las Pymes, sección 7). Solo movimientos efectivos: las "
        "ventas a crédito entran al recibir el abono. El ERP no registra todavía actividades "
        "de inversión ni de financiación.",
    )


def balance(sesion: Session, c: Contexto) -> Informe:
    b = estados.balance(sesion)
    columnas = [
        Columna("Partida", ancho=4),
        Columna("Valor", P, 2, sumar=True),
        Columna("% del activo", PCT),
    ]
    return Informe(
        codigo=_codigo("BG", c),
        titulo="Estado de situación financiera",
        periodo=f"Al {b.fecha:%d/%m/%Y}",
        resumen=[
            ("Activo corriente", b.total_activo_corriente, P),
            ("Activo no corriente", b.total_activo_no_corriente, P),
            ("Total activos", b.total_activos, P),
            ("Pasivo corriente", b.total_pasivo_corriente, P),
            ("Total pasivos", b.total_pasivos, P),
            ("Total patrimonio", b.total_patrimonio, P),
            ("Capital de trabajo", b.capital_de_trabajo, P),
            ("Endeudamiento", b.endeudamiento_pct, PCT),
        ],
        hojas=[
            Hoja(
                "Activo corriente",
                columnas,
                [[a.nombre, a.valor, a.participacion_pct] for a in b.activo_corriente],
            ),
            Hoja(
                "Pasivo corriente",
                columnas,
                [[p.nombre, p.valor, p.participacion_pct] for p in b.pasivo_corriente],
            ),
            Hoja(
                "Patrimonio",
                columnas,
                [[p.nombre, p.valor, p.participacion_pct] for p in b.patrimonio],
            ),
        ],
        nota=None
        if b.caja_contada
        else "El efectivo no se ha contado: el activo corriente está incompleto.",
    )


# --- Cartera, inventario y kardex -------------------------------------------------


def _tramo(dias: int) -> str:
    for limite, nombre in TRAMOS_MORA:
        if dias <= limite:
            return nombre
    return MAS_DE_90


def cartera_por_edades(sesion: Session, c: Contexto) -> Informe:
    dia = hoy()
    filas = sesion.execute(
        select(
            Tercero.nombre,
            Tercero.celular,
            Venta.numero,
            Venta.fecha,
            CuentaPorCobrar.fecha_vencimiento,
            CuentaPorCobrar.saldo,
        )
        .join(Venta, Venta.id == CuentaPorCobrar.venta_id)
        .join(Tercero, Tercero.id == CuentaPorCobrar.cliente_id)
        .where(CuentaPorCobrar.estado == EstadoCuenta.PENDIENTE, CuentaPorCobrar.saldo > 0)
        .order_by(CuentaPorCobrar.fecha_vencimiento)
    ).all()
    por_tramo: dict[str, Decimal] = {n: Decimal(0) for _, n in TRAMOS_MORA} | {
        MAS_DE_90: Decimal(0)
    }
    detalle = []
    for nombre, celular, numero, fecha, vence, saldo in filas:
        mora = max((dia - vence).days, 0)
        tramo = _tramo(mora)
        por_tramo[tramo] += saldo
        detalle.append([nombre, celular, numero, fecha.date(), vence, mora, tramo, saldo])
    return Informe(
        codigo=_codigo("CE", c),
        titulo="Cartera por edades",
        periodo=c.etiqueta,
        resumen=[(t, v, P) for t, v in por_tramo.items()],
        hojas=[
            Hoja(
                "Detalle",
                [
                    Columna("Cliente", ancho=4),
                    Columna("Celular", ancho=2),
                    Columna("Venta", ancho=2),
                    Columna("Fecha", F, 2),
                    Columna("Vence", F, 2),
                    Columna("Días de mora", E, 2),
                    Columna("Tramo", ancho=2),
                    Columna("Saldo", P, 2, sumar=True),
                ],
                detalle,
            )
        ],
        nota=_corte(c),
    )


def inventario_valorizado(sesion: Session, c: Contexto) -> Informe:
    filas = sesion.execute(
        select(
            Variante.sku,
            Producto.nombre,
            Categoria.nombre,
            func.sum(Lote.cantidad_disponible),
            func.sum(Lote.cantidad_disponible * Lote.costo_unitario),
        )
        .join(Variante, Variante.id == Lote.variante_id)
        .join(Producto, Producto.id == Variante.producto_id)
        .join(Categoria, Categoria.id == Producto.categoria_id)
        .where(Lote.cantidad_disponible > 0)
        .group_by(Variante.sku, Producto.nombre, Categoria.nombre)
        .order_by(Categoria.nombre, Producto.nombre, Variante.sku)
    ).all()
    return Informe(
        codigo=_codigo("IV", c),
        titulo="Inventario valorizado",
        periodo=c.etiqueta,
        hojas=[
            Hoja(
                "Existencias",
                [
                    Columna("SKU", ancho=2),
                    Columna("Producto", ancho=4),
                    Columna("Categoría", ancho=2),
                    Columna("Unidades", E, sumar=True),
                    Columna("Costo promedio", P, 2),
                    Columna("Valor al costo", P, 2, sumar=True),
                ],
                [
                    [s, p, cat, int(u), (Decimal(v) / u).quantize(Decimal(1)), Decimal(v)]
                    for s, p, cat, u, v in filas
                ],
            )
        ],
        nota="Valorizado al costo PEPS real de cada lote, con el flete incluido. " + _corte(c),
    )


def kardex(sesion: Session, c: Contexto) -> Informe:
    filas = sesion.execute(
        select(
            Movimiento.fecha,
            Variante.sku,
            Producto.nombre,
            Movimiento.tipo,
            Movimiento.documento_tipo,
            Movimiento.cantidad,
            Movimiento.costo_total,
        )
        .join(Variante, Variante.id == Movimiento.variante_id)
        .join(Producto, Producto.id == Variante.producto_id)
        .where(Movimiento.fecha >= c.periodo.inicio, Movimiento.fecha < c.periodo.fin)
        .order_by(Movimiento.fecha, Movimiento.creado_en)
    ).all()
    return Informe(
        codigo=_codigo("KX", c),
        titulo="Kardex del mes",
        periodo=c.etiqueta,
        hojas=[
            Hoja(
                "Movimientos",
                [
                    Columna("Fecha", Tipo.FECHA_HORA, 2),
                    Columna("SKU", ancho=2),
                    Columna("Producto", ancho=3),
                    Columna("Movimiento", ancho=3),
                    Columna("Documento", ancho=2),
                    Columna("Entrada", E),
                    Columna("Salida", E),
                    Columna("Costo", P, 2),
                ],
                [
                    [
                        fecha,
                        sku,
                        producto,
                        str(tipo).replace("_", " ").capitalize(),
                        documento,
                        cantidad if str(tipo).startswith("ENTRADA") else None,
                        None if str(tipo).startswith("ENTRADA") else cantidad,
                        costo,
                    ]
                    for fecha, sku, producto, tipo, documento, cantidad, costo in filas
                ],
            )
        ],
    )


# --- Libros del mes ---------------------------------------------------------------


def libro_de_ventas(sesion: Session, c: Contexto) -> Informe:
    ventas = sesion.scalars(
        select(Venta)
        .where(Venta.fecha >= c.periodo.inicio, Venta.fecha < c.periodo.fin)
        .order_by(Venta.fecha, Venta.numero)
    )
    return Informe(
        codigo=_codigo("LV", c),
        titulo="Libro de ventas",
        periodo=c.etiqueta,
        hojas=[
            Hoja(
                "Ventas",
                [
                    Columna("Número", ancho=2),
                    Columna("Fecha", FH, 2),
                    Columna("Cliente", ancho=4),
                    Columna("Documento", ancho=2),
                    Columna("Pago", ancho=2),
                    Columna("Subtotal", P, 2, sumar=True),
                    Columna("Descuento", P, 2, sumar=True),
                    Columna("IVA", P, 2, sumar=True),
                    Columna("Total", P, 2, sumar=True),
                    Columna("Estado", ancho=2),
                ],
                [
                    [
                        v.numero,
                        v.fecha,
                        v.cliente_nombre,
                        v.cliente_numero_documento,
                        str(v.forma_pago).capitalize(),
                        v.subtotal,
                        v.descuento,
                        v.iva,
                        v.total,
                        str(v.estado).capitalize(),
                    ]
                    for v in ventas
                ],
            )
        ],
        nota="Comprobantes internos de venta: no reemplazan la factura electrónica de la DIAN.",
    )


def compras_y_proveedores(sesion: Session, c: Contexto) -> Informe:
    compras = sesion.execute(
        select(Compra, Tercero.nombre)
        .join(Tercero, Tercero.id == Compra.proveedor_id)
        .where(Compra.fecha >= c.periodo.inicio, Compra.fecha < c.periodo.fin)
        .order_by(Compra.fecha)
    ).all()
    deudas = sesion.execute(
        select(
            Tercero.nombre,
            Compra.numero,
            Compra.factura_proveedor,
            CuentaPorPagar.fecha_vencimiento,
            CuentaPorPagar.saldo,
        )
        .join(Compra, Compra.id == CuentaPorPagar.compra_id)
        .join(Tercero, Tercero.id == CuentaPorPagar.proveedor_id)
        .where(CuentaPorPagar.estado == EstadoCuentaPorPagar.PENDIENTE)
        .order_by(CuentaPorPagar.fecha_vencimiento)
    ).all()
    return Informe(
        codigo=_codigo("CP", c),
        titulo="Compras y proveedores",
        periodo=c.etiqueta,
        hojas=[
            Hoja(
                "Compras del mes",
                [
                    Columna("Número", ancho=2),
                    Columna("Fecha", F, 2),
                    Columna("Proveedor", ancho=3),
                    Columna("Factura", ancho=2),
                    Columna("Pago", ancho=2),
                    Columna("Mercancía", P, 2, sumar=True),
                    Columna("Flete", P, 2, sumar=True),
                    Columna("Total", P, 2, sumar=True),
                    Columna("Estado", ancho=2),
                ],
                [
                    [
                        compra.numero,
                        compra.fecha.date(),
                        proveedor,
                        compra.factura_proveedor,
                        str(compra.forma_pago).capitalize(),
                        compra.subtotal,
                        compra.transporte,
                        compra.total,
                        str(compra.estado).capitalize(),
                    ]
                    for compra, proveedor in compras
                ],
            ),
            Hoja(
                "Cuentas por pagar",
                [
                    Columna("Proveedor", ancho=3),
                    Columna("Compra", ancho=2),
                    Columna("Factura", ancho=2),
                    Columna("Vence", F, 2),
                    Columna("Saldo", P, 2, sumar=True),
                ],
                [list(fila) for fila in deudas],
            ),
        ],
    )


def gastos_del_mes(sesion: Session, c: Contexto) -> Informe:
    gastos = sesion.execute(
        select(Gasto, CategoriaGasto.nombre)
        .join(CategoriaGasto, CategoriaGasto.id == Gasto.categoria_id)
        .where(Gasto.fecha >= c.periodo.desde, Gasto.fecha <= c.periodo.hasta)
        .order_by(Gasto.fecha, Gasto.numero)
    ).all()
    return Informe(
        codigo=_codigo("GM", c),
        titulo="Gastos del mes",
        periodo=c.etiqueta,
        hojas=[
            Hoja(
                "Gastos",
                [
                    Columna("Número", ancho=2),
                    Columna("Fecha", F, 2),
                    Columna("Categoría", ancho=2),
                    Columna("Descripción", ancho=4),
                    Columna("Beneficiario", ancho=3),
                    Columna("Medio", ancho=2),
                    Columna("Valor", P, 2, sumar=True),
                    Columna("Estado", ancho=2),
                ],
                [
                    [
                        g.numero,
                        g.fecha,
                        categoria,
                        g.descripcion,
                        g.beneficiario,
                        str(g.medio_pago).capitalize(),
                        g.valor if str(g.estado) == "REGISTRADO" else Decimal(0),
                        str(g.estado).capitalize(),
                    ]
                    for g, categoria in gastos
                ],
            )
        ],
        nota="Los gastos anulados aparecen con valor cero para que la numeración no tenga huecos.",
    )


def clientes_por_grupo(sesion: Session, c: Contexto) -> Informe:
    filas, _ = clientes.detalle(sesion, OrdenClientes.GANANCIA, 100_000, 0)
    return Informe(
        codigo=_codigo("CG", c),
        titulo="Clientes por grupo",
        periodo=c.etiqueta,
        hojas=[
            Hoja(
                "Clientes",
                [
                    Columna("Cliente", ancho=4),
                    Columna("Municipio", ancho=2),
                    Columna("Grupo", ancho=2),
                    Columna("Compras", E),
                    Columna("Ha comprado", P, 2, sumar=True),
                    Columna("Ganancia", P, 2, sumar=True),
                    Columna("Margen", PCT),
                    Columna("Paga en (días)", E),
                    Columna("Vuelve cada (días)", E),
                ],
                [
                    [
                        f.nombre,
                        f.municipio,
                        str(f.segmento).replace("_", " ").capitalize(),
                        f.compras,
                        f.ha_comprado,
                        f.ganancia,
                        f.margen_pct,
                        f.paga_en_dias,
                        f.vuelve_cada_dias,
                    ]
                    for f in filas
                ],
            )
        ],
        nota=_corte(c),
    )


def auditoria(sesion: Session, c: Contexto) -> Informe:
    registros = sesion.scalars(
        select(RegistroAuditoria)
        .where(
            RegistroAuditoria.creado_en >= c.periodo.inicio,
            RegistroAuditoria.creado_en < c.periodo.fin,
        )
        .order_by(RegistroAuditoria.creado_en)
    )
    return Informe(
        codigo=_codigo("AU", c),
        titulo="Auditoría",
        periodo=c.etiqueta,
        hojas=[
            Hoja(
                "Registro de auditoría",
                [
                    Columna("Fecha", FH, 2),
                    Columna("Usuario", ancho=3),
                    Columna("Qué", ancho=2),
                    Columna("Acción", ancho=2),
                    Columna("Detalle", ancho=6),
                ],
                [
                    [
                        r.creado_en,
                        r.usuario_correo or "Sistema",
                        r.entidad,
                        r.accion.capitalize(),
                        json.dumps(r.despues, ensure_ascii=False)[:200] if r.despues else None,
                    ]
                    for r in registros
                ],
            )
        ],
    )


INFORMES: dict[str, Definicion] = {
    d.codigo: d
    for d in [
        Definicion(
            "estado-de-resultados",
            "ER",
            "Estado de resultados",
            "Ingresos, costo de ventas, gastos y utilidad por función",
            Formato.PDF,
            True,
            estado_de_resultados,
        ),
        Definicion(
            "flujo-de-caja",
            "FC",
            "Estado de flujos de efectivo",
            "Cobros y pagos efectivos por actividades",
            Formato.PDF,
            False,
            flujo_de_caja,
        ),
        Definicion(
            "cartera-por-edades",
            "CE",
            "Cartera por edades",
            "Saldos por cliente y antigüedad de la deuda",
            Formato.EXCEL,
            True,
            cartera_por_edades,
        ),
        Definicion(
            "inventario-valorizado",
            "IV",
            "Inventario valorizado",
            "Existencias valorizadas al costo",
            Formato.EXCEL,
            True,
            inventario_valorizado,
        ),
        Definicion(
            "kardex",
            "KX",
            "Kardex del mes",
            "Cada movimiento con su documento",
            Formato.EXCEL,
            False,
            kardex,
        ),
        Definicion(
            "libro-de-ventas",
            "LV",
            "Libro de ventas",
            "Todas las ventas del mes, en orden",
            Formato.EXCEL,
            True,
            libro_de_ventas,
        ),
        Definicion(
            "compras-y-proveedores",
            "CP",
            "Compras y proveedores",
            "Recepciones, fletes y cuentas por pagar",
            Formato.EXCEL,
            True,
            compras_y_proveedores,
        ),
        Definicion(
            "gastos-del-mes",
            "GM",
            "Gastos del mes",
            "Gastos por categoría y sección",
            Formato.PDF,
            True,
            gastos_del_mes,
        ),
        Definicion(
            "clientes-por-grupo",
            "CG",
            "Clientes por grupo",
            "Segmentación RFM: campeones, leales, en riesgo y perdidos",
            Formato.EXCEL,
            False,
            clientes_por_grupo,
        ),
        Definicion(
            "balance",
            "BG",
            "Estado de situación financiera",
            "Activos, pasivos y patrimonio a la fecha de corte",
            Formato.PDF,
            False,
            balance,
        ),
        Definicion(
            "auditoria",
            "AU",
            "Auditoría",
            "Acciones de los usuarios con fecha, hora y detalle",
            Formato.PDF,
            False,
            auditoria,
        ),
    ]
}

# Cómo se agrupan en la pantalla de Reportes
GRUPOS = {
    "estado-de-resultados": "FINANCIEROS",
    "balance": "FINANCIEROS",
    "flujo-de-caja": "FINANCIEROS",
    "libro-de-ventas": "OPERACION",
    "compras-y-proveedores": "OPERACION",
    "gastos-del-mes": "OPERACION",
    "inventario-valorizado": "INVENTARIO",
    "kardex": "INVENTARIO",
    "cartera-por-edades": "CLIENTES",
    "clientes-por-grupo": "CLIENTES",
    "auditoria": "CONTROL",
}
