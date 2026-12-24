"""Clientes: datos de contacto, crédito y autorización de datos (Ley 1581 de 2012)."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import Session

from everest_api.core.busqueda import contiene
from everest_api.core.errores import Conflicto, ErrorDeNegocio, NoEncontrado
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
    SegmentoRFM,
)
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.terceros.modelos import Tercero
from everest_api.modulos.terceros.servicio import aplicar_cambios, buscar_por_documento
from everest_api.modulos.territorio.servicio import ubicacion, validar_municipio
from everest_api.modulos.ventas.modelos import Venta

OBLIGATORIOS_CLIENTE = frozenset({"nombre", "dias_credito", "celular", "municipio_codigo"})


def describir_cliente(cliente: Tercero) -> ClienteSalida:
    return ClienteSalida(
        id=cliente.id,
        nombre=cliente.nombre,
        tipo_documento=cliente.tipo_documento,
        numero_documento=cliente.numero_documento,
        celular=cliente.celular,
        correo=cliente.correo,
        direccion=cliente.direccion,
        ubicacion=ubicacion(cliente.municipio),
        canal_origen=cliente.canal_origen,
        cupo_credito=cliente.cupo_credito,
        dias_credito=cliente.dias_credito,
        autoriza_tratamiento_datos=cliente.autoriza_tratamiento_datos,
        fecha_autorizacion=cliente.fecha_autorizacion,
        activo=cliente.activo,
        creado_en=cliente.creado_en,
    )


def obtener_cliente(sesion: Session, cliente_id: uuid.UUID) -> Tercero:
    cliente = sesion.get(Tercero, cliente_id)
    if cliente is None or not cliente.es_cliente:
        raise NoEncontrado("El cliente no existe")
    return cliente


def listar_clientes(
    sesion: Session,
    buscar: str | None,
    limite: int,
    desplazamiento: int,
    segmento: SegmentoRFM | None = None,
) -> tuple[list[ClienteListado], int]:
    """Directorio ordenado por lo que ha comprado cada cliente, de mayor a menor.

    El segmento (RFM) se calcula en Python a partir de las compras, no está en una columna:
    para filtrar por él se segmenta a todos los que coinciden con la búsqueda y después se
    pagina. Para la base de clientes de un comercio local son unos cientos de filas.
    """
    filtros: list[ColumnElement[bool]] = [Tercero.es_cliente.is_(True), Tercero.activo.is_(True)]
    if buscar:
        # Por nombre, documento o celular, sin importar tildes ni mayúsculas (RF-020)
        filtros.append(
            or_(
                contiene(Tercero.nombre, buscar),
                contiene(Tercero.numero_documento, buscar),
                contiene(Tercero.celular, buscar),
            )
        )

    compras = metricas.agregados_subconsulta()
    total_comprado = func.coalesce(compras.c.total, 0)
    consulta = (
        select(Tercero)
        .outerjoin(compras, compras.c.cliente_id == Tercero.id)
        .where(*filtros)
        .order_by(total_comprado.desc(), Tercero.nombre)
    )
    if segmento is None:
        total = sesion.scalar(select(func.count()).select_from(Tercero).where(*filtros)) or 0
        clientes = list(sesion.scalars(consulta.limit(limite).offset(desplazamiento)))
    else:
        clientes = list(sesion.scalars(consulta))

    ids = [c.id for c in clientes]
    por_cliente = metricas.agregados(sesion, ids)
    pagos = metricas.puntualidad(sesion, ids)
    listado = []
    for cliente in clientes:
        agregado = por_cliente.get(cliente.id, metricas.SIN_COMPRAS)
        segmento_cliente, puntaje = metricas.segmento_y_puntaje(agregado, pagos.get(cliente.id))
        if segmento is not None and segmento_cliente != segmento:
            continue
        listado.append(
            ClienteListado(
                id=cliente.id,
                nombre=cliente.nombre,
                celular=cliente.celular,
                ubicacion=ubicacion(cliente.municipio),
                total_comprado=agregado.total,
                numero_compras=agregado.numero_compras,
                ultima_compra=agregado.ultima,
                segmento=segmento_cliente,
                puntaje_fidelidad=puntaje,
            )
        )
    if segmento is not None:
        return listado[desplazamiento : desplazamiento + limite], len(listado)
    return listado, total


def ficha(sesion: Session, cliente_id: uuid.UUID, ver_costos: bool) -> FichaCliente:
    cliente = obtener_cliente(sesion, cliente_id)
    agregado = metricas.agregados(sesion, [cliente.id]).get(cliente.id, metricas.SIN_COMPRAS)
    pagos = metricas.puntualidad(sesion, [cliente.id]).get(cliente.id)
    segmento, puntaje = metricas.segmento_y_puntaje(agregado, pagos)
    return FichaCliente(
        cliente=describir_cliente(cliente),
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


# Quien da el crédito es quien responde por él: un vendedor registra clientes, pero el cupo
# y el plazo los fija quien puede vender por encima del cupo (la administradora)
PERMISO_CREDITO = "cartera.exceder_cupo"


def _exigir_permiso_de_credito(actor: UsuarioActual) -> None:
    if PERMISO_CREDITO not in actor.permisos:
        raise ErrorDeNegocio("El cupo y el plazo de crédito los asigna un administrador")


def _aplicar_autorizacion(cliente: Tercero, autoriza: bool) -> None:
    # La fecha es la prueba de cuándo se obtuvo el consentimiento; si se retira, se borra
    if autoriza and not cliente.autoriza_tratamiento_datos:
        cliente.fecha_autorizacion = datetime.now(UTC)
    elif not autoriza:
        cliente.fecha_autorizacion = None
    cliente.autoriza_tratamiento_datos = autoriza


def crear_cliente(sesion: Session, datos: ClienteCrear, actor: UsuarioActual) -> Tercero:
    if datos.cupo_credito:
        _exigir_permiso_de_credito(actor)
    validar_municipio(sesion, datos.municipio_codigo)
    existente = buscar_por_documento(sesion, datos.tipo_documento, datos.numero_documento)
    if existente is not None and existente.es_cliente:
        raise Conflicto("Ya existe un cliente con ese documento")

    if existente is not None:
        # Un proveedor que empieza a comprarle a Everest: mismo registro, dos roles
        cliente, accion = existente, "MARCAR_CLIENTE"
        cliente.es_cliente = True
        cliente.celular = datos.celular
        cliente.municipio_codigo = datos.municipio_codigo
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
    if {"cupo_credito", "dias_credito"} & cambios.keys():
        _exigir_permiso_de_credito(actor)
    if "municipio_codigo" in cambios:
        validar_municipio(sesion, datos.municipio_codigo)
    autoriza = cambios.pop("autoriza_tratamiento_datos", None)
    if autoriza is not None:
        _aplicar_autorizacion(cliente, autoriza)
    antes = aplicar_cambios(cliente, cambios, OBLIGATORIOS_CLIENTE)

    auditoria.registrar(
        sesion,
        entidad="Tercero",
        entidad_id=cliente.id,
        accion="ACTUALIZAR",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        antes=antes,
        despues=datos.model_dump(mode="json", exclude_unset=True),
    )
    sesion.commit()
    return cliente
