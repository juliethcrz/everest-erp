"""Clientes: datos de contacto, crédito y autorización de datos (Ley 1581 de 2012)."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import Session

from everest_api.core.errores import Conflicto, NoEncontrado
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.cartera.modelos import CuentaPorCobrar
from everest_api.modulos.clientes import metricas
from everest_api.modulos.clientes.esquemas import (
    ClienteActualizar,
    ClienteCrear,
    ClienteListado,
    ClienteSalida,
    CompraDelCliente,
    FichaCliente,
)
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.terceros.modelos import Tercero
from everest_api.modulos.terceros.servicio import CONSUMIDOR_FINAL, buscar_por_documento
from everest_api.modulos.ventas.modelos import Venta

_OBLIGATORIOS = {"nombre", "dias_credito"}


def obtener_cliente(sesion: Session, cliente_id: uuid.UUID) -> Tercero:
    cliente = sesion.get(Tercero, cliente_id)
    if cliente is None or not cliente.es_cliente:
        raise NoEncontrado("El cliente no existe")
    return cliente


def listar_clientes(
    sesion: Session, buscar: str | None, limite: int, desplazamiento: int
) -> tuple[list[ClienteListado], int]:
    """Directorio ordenado por lo que ha comprado cada cliente, de mayor a menor."""
    filtros: list[ColumnElement[bool]] = [
        Tercero.es_cliente.is_(True),
        Tercero.activo.is_(True),
        Tercero.numero_documento.is_distinct_from(CONSUMIDOR_FINAL),
    ]
    if buscar:
        patron = f"%{buscar.strip()}%"
        filtros.append(
            or_(
                Tercero.nombre.ilike(patron),
                Tercero.numero_documento.ilike(patron),
                Tercero.telefono.ilike(patron),
            )
        )

    compras = metricas.agregados_subconsulta()
    total_comprado = func.coalesce(compras.c.total, 0)
    total = sesion.scalar(select(func.count()).select_from(Tercero).where(*filtros)) or 0
    clientes = list(
        sesion.scalars(
            select(Tercero)
            .outerjoin(compras, compras.c.cliente_id == Tercero.id)
            .where(*filtros)
            .order_by(total_comprado.desc(), Tercero.nombre)
            .limit(limite)
            .offset(desplazamiento)
        )
    )

    ids = [c.id for c in clientes]
    por_cliente = metricas.agregados(sesion, ids)
    pagos = metricas.puntualidad(sesion, ids)
    listado = []
    for cliente in clientes:
        agregado = por_cliente.get(cliente.id, metricas.SIN_COMPRAS)
        segmento, puntaje = metricas.segmento_y_puntaje(agregado, pagos.get(cliente.id))
        listado.append(
            ClienteListado(
                id=cliente.id,
                nombre=cliente.nombre,
                ciudad=cliente.ciudad,
                telefono=cliente.telefono,
                total_comprado=agregado.total,
                numero_compras=agregado.numero_compras,
                ultima_compra=agregado.ultima,
                segmento=segmento,
                puntaje_fidelidad=puntaje,
            )
        )
    return listado, total


def ficha(sesion: Session, cliente_id: uuid.UUID, ver_costos: bool) -> FichaCliente:
    cliente = obtener_cliente(sesion, cliente_id)
    agregado = metricas.agregados(sesion, [cliente.id]).get(cliente.id, metricas.SIN_COMPRAS)
    pagos = metricas.puntualidad(sesion, [cliente.id]).get(cliente.id)
    segmento, puntaje = metricas.segmento_y_puntaje(agregado, pagos)
    return FichaCliente(
        cliente=ClienteSalida.model_validate(cliente),
        segmento=segmento,
        puntaje_fidelidad=puntaje,
        compras=metricas.resumen_compras(agregado, ver_costos),
        cartera=metricas.estado_cartera(sesion, cliente, pagos),
        facturacion_mensual=metricas.facturacion_mensual(sesion, cliente.id, ver_costos),
        productos_favoritos=metricas.productos_favoritos(sesion, cliente.id),
    )


def historial(
    sesion: Session, cliente_id: uuid.UUID, limite: int, desplazamiento: int
) -> tuple[list[CompraDelCliente], int]:
    obtener_cliente(sesion, cliente_id)
    total = (
        sesion.scalar(select(func.count()).select_from(Venta).where(Venta.cliente_id == cliente_id))
        or 0
    )
    filas = sesion.execute(
        select(Venta, CuentaPorCobrar.saldo, CuentaPorCobrar.fecha_vencimiento)
        .outerjoin(CuentaPorCobrar, CuentaPorCobrar.venta_id == Venta.id)
        .where(Venta.cliente_id == cliente_id)
        .order_by(Venta.fecha.desc(), Venta.numero.desc())
        .limit(limite)
        .offset(desplazamiento)
    )
    compras = [
        CompraDelCliente(
            venta_id=venta.id,
            numero=venta.numero,
            fecha=venta.fecha,
            forma_pago=venta.forma_pago,
            estado=venta.estado,
            total=venta.total,
            saldo_pendiente=saldo or Decimal("0.00"),
            vence=vence,
        )
        for venta, saldo, vence in filas
    ]
    return compras, total


def _aplicar_autorizacion(cliente: Tercero, autoriza: bool) -> None:
    # La fecha es la prueba de cuándo se obtuvo el consentimiento; si se retira, se borra
    if autoriza and not cliente.autoriza_tratamiento_datos:
        cliente.fecha_autorizacion = datetime.now(UTC)
    elif not autoriza:
        cliente.fecha_autorizacion = None
    cliente.autoriza_tratamiento_datos = autoriza


def crear_cliente(sesion: Session, datos: ClienteCrear, actor: UsuarioActual) -> Tercero:
    existente = buscar_por_documento(sesion, datos.tipo_documento, datos.numero_documento)
    if existente is not None and existente.es_cliente:
        raise Conflicto("Ya existe un cliente con ese documento")

    if existente is not None:
        # Un proveedor que empieza a comprarle a Everest: mismo registro, dos roles
        cliente, accion = existente, "MARCAR_CLIENTE"
        cliente.es_cliente = True
        cliente.cupo_credito = datos.cupo_credito
        cliente.dias_credito = datos.dias_credito
    else:
        valores = datos.model_dump(exclude={"autoriza_tratamiento_datos"})
        cliente = Tercero(**valores, es_cliente=True, creado_por=actor.id)
        sesion.add(cliente)
        accion = "CREAR"
    _aplicar_autorizacion(cliente, datos.autoriza_tratamiento_datos)

    sesion.flush()
    auditoria.registrar(
        sesion,
        entidad="Tercero",
        entidad_id=cliente.id,
        accion=accion,
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        despues=datos.model_dump(mode="json"),
    )
    sesion.commit()
    return cliente


def actualizar_cliente(
    sesion: Session, cliente_id: uuid.UUID, datos: ClienteActualizar, actor: UsuarioActual
) -> Tercero:
    cliente = obtener_cliente(sesion, cliente_id)
    cambios = datos.model_dump(exclude_unset=True)
    antes = {campo: getattr(cliente, campo) for campo in cambios}

    autoriza = cambios.pop("autoriza_tratamiento_datos", None)
    if autoriza is not None:
        _aplicar_autorizacion(cliente, autoriza)
    for campo, valor in cambios.items():
        # Enviar null borra un dato opcional, pero nunca el nombre ni el plazo
        if valor is None and campo in _OBLIGATORIOS:
            continue
        setattr(cliente, campo, valor)

    auditoria.registrar(
        sesion,
        entidad="Tercero",
        entidad_id=cliente.id,
        accion="ACTUALIZAR",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        antes={k: str(v) if isinstance(v, Decimal) else v for k, v in antes.items()},
        despues=datos.model_dump(mode="json", exclude_unset=True),
    )
    sesion.commit()
    return cliente
