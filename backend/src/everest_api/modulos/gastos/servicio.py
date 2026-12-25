"""Gastos del negocio (RF-078 y RF-079), su presupuesto y la utilidad del mes.

La mercancía, su flete y los pagos a proveedores NO son gastos: la mercancía se vuelve
costo cuando se vende (PEPS), el flete ya va dentro de ese costo y pagarle a un proveedor
es saldar una deuda. Por eso no tienen categoría aquí y la utilidad nunca se resta dos veces.
"""

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import ColumnElement, delete, func, or_, select
from sqlalchemy.orm import Session

from everest_api.core.busqueda import contiene
from everest_api.core.errores import Conflicto, ErrorDeNegocio, NoEncontrado
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.finanzas import resultado
from everest_api.modulos.finanzas.resultado import CERO, Periodo, porcentaje
from everest_api.modulos.gastos.esquemas import (
    Cascada,
    CategoriaDelMes,
    CategoriaGastoCrear,
    GastoCrear,
    GastoFijoActualizar,
    GastoFijoCrear,
    GastoFijoSalida,
    GastoSalida,
    MesHistorico,
    PresupuestoMes,
    ResumenGastos,
)
from everest_api.modulos.gastos.modelos import (
    CategoriaGasto,
    EstadoGasto,
    Gasto,
    GastoFijo,
    PresupuestoGasto,
)
from everest_api.modulos.inventario.servicio import validar_sede
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.nucleo.secuencias import siguiente_numero

VIGENTE = Gasto.estado == EstadoGasto.REGISTRADO


def leer_mes(texto: str) -> Periodo:
    anio, mes = (int(parte) for parte in texto.split("-"))
    return Periodo.mes(anio, mes)


def _clave(periodo: Periodo) -> str:
    return periodo.desde.strftime("%Y-%m")


# --- Categorías ----------------------------------------------------------------------


def listar_categorias(sesion: Session) -> list[CategoriaGasto]:
    return list(
        sesion.scalars(
            select(CategoriaGasto)
            .where(CategoriaGasto.activo.is_(True))
            .order_by(CategoriaGasto.nombre)
        )
    )


def crear_categoria(sesion: Session, datos: CategoriaGastoCrear) -> CategoriaGasto:
    if sesion.scalar(select(CategoriaGasto.id).where(CategoriaGasto.nombre == datos.nombre)):
        raise Conflicto("Ya existe esa categoría")
    categoria = CategoriaGasto(nombre=datos.nombre, grupo=datos.grupo)
    sesion.add(categoria)
    sesion.commit()
    return categoria


def _categoria(sesion: Session, categoria_id: uuid.UUID) -> CategoriaGasto:
    categoria = sesion.get(CategoriaGasto, categoria_id)
    if categoria is None or not categoria.activo:
        raise ErrorDeNegocio("La categoría no existe")
    return categoria


# --- Gastos --------------------------------------------------------------------------


def describir(gasto: Gasto) -> GastoSalida:
    return GastoSalida(
        id=gasto.id,
        numero=gasto.numero,
        fecha=gasto.fecha,
        categoria_id=gasto.categoria_id,
        categoria=gasto.categoria.nombre,
        descripcion=gasto.descripcion,
        beneficiario=gasto.beneficiario,
        medio_pago=gasto.medio_pago,
        valor=gasto.valor,
        es_fijo=gasto.gasto_fijo_id is not None,
        estado=gasto.estado,
        motivo_anulacion=gasto.motivo_anulacion,
        registrado_por=gasto.creado_por,
        creado_en=gasto.creado_en,
    )


def _exigir_que_no_este_registrado(sesion: Session, fijo_id: uuid.UUID, fecha: date) -> None:
    # Un doble clic o dos personas registrando el arriendo duplicarían el gasto del mes
    periodo = Periodo.mes(fecha.year, fecha.month)
    ya = sesion.scalar(
        select(Gasto.numero).where(
            VIGENTE,
            Gasto.gasto_fijo_id == fijo_id,
            Gasto.fecha >= periodo.desde,
            Gasto.fecha <= periodo.hasta,
        )
    )
    if ya is not None:
        raise Conflicto(f"Ese gasto fijo ya se registró este mes ({ya})")


def registrar(sesion: Session, datos: GastoCrear, actor: UsuarioActual) -> Gasto:
    _categoria(sesion, datos.categoria_id)
    validar_sede(sesion, datos.sede_id)
    if datos.fecha > datetime.now(resultado.BOGOTA).date():
        raise ErrorDeNegocio("La fecha del gasto no puede ser futura")
    if datos.gasto_fijo_id and sesion.get(GastoFijo, datos.gasto_fijo_id) is None:
        raise ErrorDeNegocio("El gasto fijo no existe")
    if datos.gasto_fijo_id:
        _exigir_que_no_este_registrado(sesion, datos.gasto_fijo_id, datos.fecha)

    gasto = Gasto(
        numero=siguiente_numero(sesion, "GASTO"), **datos.model_dump(), creado_por=actor.id
    )
    sesion.add(gasto)
    sesion.flush()
    auditoria.registrar(
        sesion,
        entidad="Gasto",
        entidad_id=gasto.id,
        accion="CREAR",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        despues=datos.model_dump(mode="json"),
    )
    sesion.commit()
    return gasto


def anular(sesion: Session, gasto_id: uuid.UUID, motivo: str, actor: UsuarioActual) -> Gasto:
    gasto = sesion.get(Gasto, gasto_id, with_for_update=True)
    if gasto is None:
        raise NoEncontrado("El gasto no existe")
    if gasto.estado == EstadoGasto.ANULADO:
        raise ErrorDeNegocio("El gasto ya está anulado")
    gasto.estado = EstadoGasto.ANULADO
    gasto.anulado_en = datetime.now(UTC)
    gasto.anulado_por = actor.id
    gasto.motivo_anulacion = motivo
    auditoria.registrar(
        sesion,
        entidad="Gasto",
        entidad_id=gasto.id,
        accion="ANULAR",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        despues={"numero": gasto.numero, "motivo": motivo},
    )
    sesion.commit()
    sesion.refresh(gasto)
    return gasto


def listar(
    sesion: Session,
    mes: str,
    categoria_id: uuid.UUID | None,
    solo_fijos: bool | None,
    buscar: str | None,
    limite: int,
    desplazamiento: int,
) -> tuple[list[Gasto], int]:
    periodo = leer_mes(mes)
    filtros: list[ColumnElement[bool]] = [
        Gasto.fecha >= periodo.desde,
        Gasto.fecha <= periodo.hasta,
    ]
    if categoria_id:
        filtros.append(Gasto.categoria_id == categoria_id)
    if solo_fijos is True:
        filtros.append(Gasto.gasto_fijo_id.is_not(None))
    elif solo_fijos is False:
        filtros.append(Gasto.gasto_fijo_id.is_(None))
    if buscar:
        filtros.append(
            or_(contiene(Gasto.descripcion, buscar), contiene(Gasto.beneficiario, buscar))
        )
    total = sesion.scalar(select(func.count()).select_from(Gasto).where(*filtros)) or 0
    gastos = sesion.scalars(
        select(Gasto)
        .where(*filtros)
        .order_by(Gasto.fecha.desc(), Gasto.numero.desc())
        .limit(limite)
        .offset(desplazamiento)
    )
    return list(gastos), total


# --- Gastos fijos --------------------------------------------------------------------


def crear_fijo(sesion: Session, datos: GastoFijoCrear, actor: UsuarioActual) -> GastoFijo:
    _categoria(sesion, datos.categoria_id)
    fijo = GastoFijo(**datos.model_dump(), creado_por=actor.id)
    sesion.add(fijo)
    sesion.commit()
    return fijo


def actualizar_fijo(sesion: Session, fijo_id: uuid.UUID, datos: GastoFijoActualizar) -> GastoFijo:
    fijo = sesion.get(GastoFijo, fijo_id)
    if fijo is None:
        raise NoEncontrado("El gasto fijo no existe")
    for campo, valor in datos.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(fijo, campo, valor)
    sesion.commit()
    return fijo


def fijos_del_mes(sesion: Session, mes: str) -> list[GastoFijoSalida]:
    """Cada gasto fijo y si ya se registró en el mes (RF-079)."""
    periodo = leer_mes(mes)
    hoy = datetime.now(resultado.BOGOTA).date()
    registrados = set(
        sesion.scalars(
            select(Gasto.gasto_fijo_id).where(
                VIGENTE, Gasto.fecha >= periodo.desde, Gasto.fecha <= periodo.hasta
            )
        )
    )
    fijos = sesion.scalars(select(GastoFijo).order_by(GastoFijo.dia_del_mes, GastoFijo.descripcion))
    salida = []
    for fijo in fijos:
        vence = periodo.desde.replace(day=fijo.dia_del_mes)
        hecho = fijo.id in registrados
        salida.append(
            GastoFijoSalida(
                id=fijo.id,
                descripcion=fijo.descripcion,
                categoria=fijo.categoria.nombre,
                beneficiario=fijo.beneficiario,
                valor=fijo.valor,
                dia_del_mes=fijo.dia_del_mes,
                medio_pago=fijo.medio_pago,
                activo=fijo.activo,
                registrado_en_el_mes=hecho,
                pendiente=fijo.activo and not hecho and vence <= hoy,
            )
        )
    return salida


def total_fijos(sesion: Session) -> Decimal:
    valor = sesion.scalar(
        select(func.coalesce(func.sum(GastoFijo.valor), 0)).where(GastoFijo.activo.is_(True))
    )
    return valor or CERO


# --- Presupuesto ---------------------------------------------------------------------


def guardar_presupuesto(
    sesion: Session, mes: str, datos: PresupuestoMes, actor: UsuarioActual
) -> None:
    """Reemplaza el presupuesto del mes: la categoría que no viene queda sin presupuesto."""
    periodo = leer_mes(mes)
    incluidas = [linea.categoria_id for linea in datos.lineas]
    sesion.execute(
        delete(PresupuestoGasto).where(
            PresupuestoGasto.mes == periodo.desde, PresupuestoGasto.categoria_id.not_in(incluidas)
        )
    )
    for linea in datos.lineas:
        _categoria(sesion, linea.categoria_id)
        existente = sesion.scalars(
            select(PresupuestoGasto).where(
                PresupuestoGasto.categoria_id == linea.categoria_id,
                PresupuestoGasto.mes == periodo.desde,
            )
        ).one_or_none()
        if existente:
            existente.valor = linea.valor
        else:
            sesion.add(
                PresupuestoGasto(
                    categoria_id=linea.categoria_id, mes=periodo.desde, valor=linea.valor
                )
            )
    auditoria.registrar(
        sesion,
        entidad="Presupuesto",
        entidad_id=mes,
        accion="GUARDAR",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        despues={"lineas": [linea.model_dump(mode="json") for linea in datos.lineas]},
    )
    sesion.commit()


def copiar_presupuesto(sesion: Session, mes: str, actor: UsuarioActual) -> None:
    """Copia el presupuesto del mes anterior, para no llenarlo desde cero cada mes."""
    anterior = leer_mes(mes).mes_anterior()
    origen = sesion.scalars(
        select(PresupuestoGasto).where(PresupuestoGasto.mes == anterior.desde)
    ).all()
    if not origen:
        raise ErrorDeNegocio("El mes anterior no tiene presupuesto para copiar")
    guardar_presupuesto(
        sesion,
        mes,
        PresupuestoMes.model_validate(
            {"lineas": [{"categoria_id": p.categoria_id, "valor": p.valor} for p in origen]}
        ),
        actor,
    )


def _presupuesto(sesion: Session, periodo: Periodo) -> dict[uuid.UUID, Decimal]:
    return dict(
        sesion.execute(
            select(PresupuestoGasto.categoria_id, PresupuestoGasto.valor).where(
                PresupuestoGasto.mes == periodo.desde
            )
        ).all()
    )


# --- Resumen e histórico -------------------------------------------------------------


def _por_categoria(sesion: Session, periodo: Periodo) -> dict[uuid.UUID, tuple[str, Decimal]]:
    filas = sesion.execute(
        select(CategoriaGasto.id, CategoriaGasto.nombre, func.sum(Gasto.valor))
        .join(Gasto, Gasto.categoria_id == CategoriaGasto.id)
        .where(VIGENTE, Gasto.fecha >= periodo.desde, Gasto.fecha <= periodo.hasta)
        .group_by(CategoriaGasto.id, CategoriaGasto.nombre)
    )
    return {f[0]: (f[1], f[2]) for f in filas}


def resumen(sesion: Session, mes: str) -> ResumenGastos:
    periodo = leer_mes(mes)
    ventas = resultado.resultado_ventas(sesion, periodo)
    total = resultado.gastos(sesion, periodo)
    total_anterior = resultado.gastos(sesion, periodo.mes_anterior())
    movimientos = (
        sesion.scalar(
            select(func.count()).where(
                VIGENTE, Gasto.fecha >= periodo.desde, Gasto.fecha <= periodo.hasta
            )
        )
        or 0
    )
    fijos_mes = (
        sesion.scalar(
            select(func.coalesce(func.sum(Gasto.valor), 0)).where(
                VIGENTE,
                Gasto.gasto_fijo_id.is_not(None),
                Gasto.fecha >= periodo.desde,
                Gasto.fecha <= periodo.hasta,
            )
        )
        or CERO
    )
    presupuesto = _presupuesto(sesion, periodo)
    reales = _por_categoria(sesion, periodo)
    nombres = {c.id: c.nombre for c in listar_categorias(sesion)}

    categorias = []
    for categoria_id in sorted(
        set(reales) | set(presupuesto), key=lambda c: reales.get(c, ("", CERO))[1], reverse=True
    ):
        nombre, real = reales.get(categoria_id, (nombres.get(categoria_id, ""), CERO))
        plan = presupuesto.get(categoria_id)
        categorias.append(
            CategoriaDelMes(
                categoria_id=categoria_id,
                categoria=nombre,
                real=real,
                participacion_pct=porcentaje(real, total),
                presupuesto=plan,
                diferencia=None if plan is None else real - plan,
                diferencia_pct=None if not plan else porcentaje(real - plan, plan),
            )
        )

    utilidad = ventas.ganancia_bruta - total
    pendientes = [f.descripcion for f in fijos_del_mes(sesion, mes) if f.pendiente]
    return ResumenGastos(
        mes=mes,
        total=total,
        movimientos=movimientos,
        variacion_pct=porcentaje(total - total_anterior, total_anterior)
        if total_anterior
        else None,
        fijos=fijos_mes,
        fijos_pct=porcentaje(fijos_mes, total),
        gasto_sobre_ventas_pct=porcentaje(total, ventas.ventas),
        punto_de_equilibrio=resultado.punto_de_equilibrio(
            total_fijos(sesion), ventas.margen_bruto_pct
        ),
        fijos_pendientes=pendientes,
        presupuesto_total=sum(presupuesto.values(), CERO) if presupuesto else None,
        cascada=Cascada(
            ventas=ventas.ventas,
            numero_ventas=ventas.numero_ventas,
            clientes=ventas.clientes,
            costo_mercancia=ventas.costo,
            iva=ventas.iva,
            ganancia_bruta=ventas.ganancia_bruta,
            margen_bruto_pct=ventas.margen_bruto_pct,
            gastos=total,
            utilidad=utilidad,
            margen_neto_pct=porcentaje(utilidad, ventas.ventas - ventas.iva),
            credito_pendiente=ventas.credito_pendiente,
        ),
        por_categoria=categorias,
    )


def historico(sesion: Session, anio: int) -> list[MesHistorico]:
    hoy = datetime.now(resultado.BOGOTA).date()
    ultimo_mes = hoy.month if anio == hoy.year else 12
    meses = []
    for numero in range(1, ultimo_mes + 1):
        periodo = Periodo.mes(anio, numero)
        ventas = resultado.resultado_ventas(sesion, periodo)
        gastado = resultado.gastos(sesion, periodo)
        plan = _presupuesto(sesion, periodo)
        meses.append(
            MesHistorico(
                mes=_clave(periodo),
                presupuesto=sum(plan.values(), CERO) if plan else None,
                gastado=gastado,
                ventas=ventas.ventas,
                gasto_sobre_ventas_pct=porcentaje(gastado, ventas.ventas),
                utilidad=ventas.ganancia_bruta - gastado,
            )
        )
    return meses


def mes_actual() -> str:
    return datetime.now(resultado.BOGOTA).strftime("%Y-%m")
