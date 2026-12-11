"""Consultas de inventario.

Las existencias no se guardan en una columna aparte: son la suma de lo disponible en
los lotes. Así nunca hay dos verdades que se puedan desincronizar.
"""

import uuid
from decimal import Decimal

from sqlalchemy import ColumnElement, and_, case, func, or_, select
from sqlalchemy.orm import Session

from everest_api.core.busqueda import contiene
from everest_api.core.errores import NoEncontrado
from everest_api.modulos.catalogo.modelos import Producto, Variante
from everest_api.modulos.inventario.esquemas import Existencia, Kardex, LineaKardex
from everest_api.modulos.inventario.modelos import Lote, Movimiento
from everest_api.modulos.nucleo.modelos import Sede

CENTAVO = Decimal("0.01")


def listar_sedes(sesion: Session) -> list[Sede]:
    return list(sesion.scalars(select(Sede).where(Sede.activo.is_(True)).order_by(Sede.nombre)))


def validar_sede(sesion: Session, sede_id: uuid.UUID) -> Sede:
    sede = sesion.get(Sede, sede_id)
    if sede is None or not sede.activo:
        raise NoEncontrado("La sede no existe")
    return sede


def listar_existencias(
    sesion: Session,
    sede_id: uuid.UUID,
    buscar: str | None,
    solo_bajo_minimo: bool,
    ver_costos: bool,
    limite: int,
    desplazamiento: int,
) -> tuple[list[Existencia], int]:
    validar_sede(sesion, sede_id)
    cantidad = func.coalesce(func.sum(Lote.cantidad_disponible), 0)
    valor = func.coalesce(func.sum(Lote.cantidad_disponible * Lote.costo_unitario), 0)

    filtros: list[ColumnElement[bool]] = [Variante.activo.is_(True), Producto.activo.is_(True)]
    if buscar:
        filtros.append(or_(contiene(Producto.nombre, buscar), contiene(Variante.sku, buscar)))

    consulta = (
        select(
            Variante.id,
            Variante.sku,
            Producto.nombre,
            Variante.atributos,
            Variante.stock_minimo,
            cantidad.label("cantidad"),
            valor.label("valor"),
        )
        .join(Producto, Producto.id == Variante.producto_id)
        # LEFT JOIN: una variante sin lotes en la sede aparece con 0, no desaparece
        .outerjoin(Lote, and_(Lote.variante_id == Variante.id, Lote.sede_id == sede_id))
        .where(*filtros)
        .group_by(Variante.id, Producto.nombre)
    )
    if solo_bajo_minimo:
        consulta = consulta.having(cantidad <= Variante.stock_minimo)

    total = sesion.scalar(select(func.count()).select_from(consulta.subquery())) or 0
    filas = sesion.execute(
        consulta.order_by(Producto.nombre, Variante.sku).limit(limite).offset(desplazamiento)
    )
    existencias = [
        Existencia(
            variante_id=fila.id,
            sku=fila.sku,
            producto=fila.nombre,
            atributos=fila.atributos,
            cantidad=fila.cantidad,
            stock_minimo=fila.stock_minimo,
            bajo_minimo=fila.cantidad <= fila.stock_minimo,
            costo_promedio=(
                (Decimal(fila.valor) / fila.cantidad).quantize(CENTAVO)
                if ver_costos and fila.cantidad
                else None
            ),
        )
        for fila in filas
    ]
    return existencias, total


def obtener_kardex(
    sesion: Session, variante_id: uuid.UUID, sede_id: uuid.UUID, ver_costos: bool, limite: int
) -> Kardex:
    validar_sede(sesion, sede_id)
    variante = sesion.get(Variante, variante_id)
    if variante is None:
        raise NoEncontrado("La variante no existe")

    con_signo = case(
        (Movimiento.tipo.startswith("ENTRADA"), Movimiento.cantidad), else_=-Movimiento.cantidad
    )
    orden = (Movimiento.fecha, Movimiento.creado_en, Movimiento.id)
    # El saldo acumulado lo calcula PostgreSQL con una función de ventana sobre toda la
    # historia; después se recortan solo los últimos movimientos para mostrar
    historia = (
        select(Movimiento, func.sum(con_signo).over(order_by=orden).label("saldo"))
        .where(Movimiento.variante_id == variante_id, Movimiento.sede_id == sede_id)
        .subquery()
    )
    recientes = (historia.c.fecha.desc(), historia.c.creado_en.desc(), historia.c.id.desc())
    filas = sesion.execute(select(historia).order_by(*recientes).limit(limite)).all()

    lineas = [
        LineaKardex(
            fecha=f.fecha,
            tipo=f.tipo,
            entrada=f.cantidad if f.tipo.startswith("ENTRADA") else 0,
            salida=0 if f.tipo.startswith("ENTRADA") else f.cantidad,
            saldo=f.saldo,
            costo_total=f.costo_total if ver_costos else None,
            documento_tipo=f.documento_tipo,
            documento_id=f.documento_id,
            observaciones=f.observaciones,
        )
        for f in reversed(filas)
    ]
    return Kardex(
        variante_id=variante.id,
        sku=variante.sku,
        sede_id=sede_id,
        saldo_actual=filas[0].saldo if filas else 0,
        movimientos=lineas,
    )
