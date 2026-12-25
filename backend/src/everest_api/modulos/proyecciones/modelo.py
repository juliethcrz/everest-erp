"""El modelo de proyección: un solo cálculo para Proyecciones e Inteligencia.

1. Se toma la historia mes a mes y se descartan los meses que la dañarían: el mes en
   curso, el primer mes del sistema si arrancó a medias y los meses atípicos.
2. Cada mes se divide por su índice de temporada para saber cuánto habría vendido un mes
   normal. La base es la suma de lo vendido dividida por la suma de los índices.
3. Un mes futuro vende la base por su índice, crecida al ritmo que elija la dueña.

Los índices salen de los datos propios cuando hay dos años completos; antes se usan los
del comercio textil colombiano (RF-104), con los picos de mayo y diciembre.
"""

import math
import statistics
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.estadisticas.periodo import Rango, Vista, primera_venta, sumar_meses
from everest_api.modulos.estadisticas.productos import margen_contra_catalogo
from everest_api.modulos.finanzas import resultado
from everest_api.modulos.finanzas.resultado import CERO, Periodo, porcentaje
from everest_api.modulos.gastos import servicio as gastos
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.proyecciones.esquemas import (
    Base,
    Escenario,
    FuenteIndices,
    MesDelModelo,
    MesProyectado,
    Supuestos,
    SupuestosActualizar,
)
from everest_api.modulos.proyecciones.modelos import SupuestosProyeccion
from everest_api.modulos.tablero.servicio import hoy
from everest_api.modulos.ventas.modelos import EstadoVenta, Venta

# Comercio textil del hogar en Colombia: bajo en enero, picos en mayo y diciembre
INDICES_TEXTILES = [
    Decimal(x)
    for x in (
        "0.669", "0.771", "0.926", "0.771", "1.028", "0.977",
        "0.874", "1.028", "1.049", "1.131", "1.234", "1.543",
    )
]  # fmt: skip
MAXIMO_MESES_HISTORIA = 24
MESES_MINIMOS = 3
# Un mes que, quitada la temporada, vende menos de la mitad o más del doble que la
# mediana no es representativo: un cierre por obra, una venta mayorista única
ATIPICO_BAJO, ATIPICO_ALTO = Decimal("0.5"), Decimal(2)
UNO = Decimal(1)
MIL = Decimal("0.001")


def _pesos(valor: Decimal) -> Decimal:
    return valor.quantize(UNO, ROUND_HALF_UP)


# --- Supuestos --------------------------------------------------------------------


def _fila_supuestos(sesion: Session) -> SupuestosProyeccion:
    fila = sesion.scalars(select(SupuestosProyeccion).limit(1)).one_or_none()
    if fila is None:
        fila = SupuestosProyeccion()
        sesion.add(fila)
        sesion.flush()
    return fila


def supuestos(sesion: Session) -> Supuestos:
    return Supuestos.model_validate(_fila_supuestos(sesion))


def guardar_supuestos(
    sesion: Session, datos: SupuestosActualizar, actor: UsuarioActual
) -> Supuestos:
    fila = _fila_supuestos(sesion)
    cambios = datos.model_dump(exclude_unset=True, exclude_none=True)
    antes = {campo: str(getattr(fila, campo)) for campo in cambios}
    for campo, valor in cambios.items():
        setattr(fila, campo, valor)
    if "caja_contada" in cambios:
        fila.caja_contada_el = hoy()
    fila.actualizado_por = actor.correo
    auditoria.registrar(
        sesion,
        entidad="SupuestosProyeccion",
        entidad_id=fila.id,
        accion="ACTUALIZAR",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        antes=antes,
        despues=datos.model_dump(mode="json", exclude_unset=True, exclude_none=True),
    )
    sesion.commit()
    return Supuestos.model_validate(fila)


# --- Historia y base --------------------------------------------------------------


@dataclass(frozen=True)
class _Mes:
    inicio: date
    datos: resultado.ResultadoVentas
    dias_con_ventas: int


def _historia(sesion: Session) -> list[_Mes]:
    """Los meses cerrados, hasta 24, del más antiguo al más reciente."""
    primera = primera_venta(sesion)
    if primera is None:
        return []
    actual = hoy().replace(day=1)
    desde = max(primera.replace(day=1), sumar_meses(actual, -MAXIMO_MESES_HISTORIA))
    dia_local = cast(func.timezone("America/Bogota", Venta.fecha), Date)
    meses = []
    cursor = desde
    while cursor < actual:
        periodo = Periodo.mes(cursor.year, cursor.month)
        dias = sesion.scalar(
            select(func.count(func.distinct(dia_local))).where(
                Venta.estado == EstadoVenta.CONFIRMADA,
                Venta.fecha >= periodo.inicio,
                Venta.fecha < periodo.fin,
            )
        )
        meses.append(_Mes(cursor, resultado.resultado_ventas(sesion, periodo), dias or 0))
        cursor = sumar_meses(cursor, 1)
    return meses


def _indices(meses: list[_Mes], usados: list[bool]) -> tuple[list[Decimal], FuenteIndices]:
    """Índices propios si cada mes del calendario se ha visto al menos dos veces."""
    por_mes: dict[int, list[Decimal]] = {m: [] for m in range(1, 13)}
    for mes, usado in zip(meses, usados, strict=True):
        if usado:
            por_mes[mes.inicio.month].append(mes.datos.ventas)
    if any(len(v) < 2 for v in por_mes.values()):
        return INDICES_TEXTILES, FuenteIndices.TEXTIL_PRECARGADO
    promedios = [sum(v, CERO) / len(v) for v in por_mes.values()]
    general = sum(promedios, CERO) / 12
    return [(p / general).quantize(MIL) for p in promedios], FuenteIndices.PROPIOS


def _validar(meses: list[_Mes], primera: date | None) -> list[str | None]:
    motivos: list[str | None] = [None] * len(meses)
    if (
        meses
        and primera is not None
        and primera.day > 1
        and meses[0].inicio == primera.replace(day=1)
    ):
        motivos[0] = "Primer mes de operación: período incompleto"
    desestacionalizado = {
        i: m.datos.ventas / INDICES_TEXTILES[m.inicio.month - 1]
        for i, m in enumerate(meses)
        if motivos[i] is None
    }
    if desestacionalizado:
        mediana = Decimal(statistics.median(desestacionalizado.values()))
        for i, valor in desestacionalizado.items():
            if mediana and not ATIPICO_BAJO * mediana <= valor <= ATIPICO_ALTO * mediana:
                motivos[i] = "Mes atípico: valores fuera del rango habitual"
    return motivos


def caja_hoy(sesion: Session, fila: SupuestosProyeccion) -> Decimal | None:
    """La caja contada más todo lo que entró y salió desde el día siguiente al conteo."""
    if fila.caja_contada is None or fila.caja_contada_el is None:
        return None
    desde = date.fromordinal(fila.caja_contada_el.toordinal() + 1)
    if desde > hoy():
        return fila.caja_contada
    return fila.caja_contada + resultado.flujo_de_caja(sesion, Periodo(desde, hoy())).neto


def base(sesion: Session) -> Base:
    meses = _historia(sesion)
    motivos = _validar(meses, primera_venta(sesion))
    usados = [m is None for m in motivos]
    indices, fuente = _indices(meses, usados)
    validos = [m for m, u in zip(meses, usados, strict=True) if u]

    vendido = sum((m.datos.ventas for m in validos), CERO)
    suma_indices = sum((indices[m.inicio.month - 1] for m in validos), CERO)
    sin_iva = sum((m.datos.ventas - m.datos.iva for m in validos), CERO)
    ganancia = sum((m.datos.ganancia_bruta for m in validos), CERO)
    numero = sum(m.datos.numero_ventas for m in validos)
    n = len(validos)

    margen = porcentaje(ganancia, sin_iva)
    proporcion = (sin_iva / vendido).quantize(Decimal("0.0001")) if vendido else UNO
    fila = _fila_supuestos(sesion)
    fijos = gastos.total_fijos(sesion)
    adicionales = fila.gastos_fijos_adicionales
    return Base(
        base_mensual=_pesos(vendido / suma_indices) if suma_indices else CERO,
        meses_usados=n,
        margen_bruto_pct=margen,
        proporcion_sin_iva=proporcion,
        descuentos_pct=_descuentos_pct(sesion, validos),
        ticket_promedio=_pesos(vendido / numero) if numero else CERO,
        ventas_por_mes=Decimal(numero / n).quantize(Decimal("0.1")) if n else CERO,
        clientes_por_mes=Decimal(sum(m.datos.clientes for m in validos) / n).quantize(
            Decimal("0.1")
        )
        if n
        else CERO,
        dias_con_ventas_por_mes=Decimal(sum(m.dias_con_ventas for m in validos) / n).quantize(
            Decimal("0.1")
        )
        if n
        else CERO,
        gastos_fijos=fijos,
        gastos_fijos_adicionales=adicionales,
        para_no_perder=venta_necesaria(fijos + adicionales, margen, proporcion),
        para_vivir=venta_necesaria(
            fijos + adicionales + fila.retiro_mensual + fila.reinversion_mensual, margen, proporcion
        ),
        caja_hoy=caja_hoy(sesion, fila),
        indices=indices,
        fuente_indices=fuente,
        meses=[
            MesDelModelo(
                mes=m.inicio.strftime("%Y-%m"),
                ventas=m.datos.ventas,
                numero_ventas=m.datos.numero_ventas,
                margen_bruto_pct=m.datos.margen_bruto_pct,
                indice=indices[m.inicio.month - 1],
                usado=motivo is None,
                motivo=motivo,
            )
            for m, motivo in zip(meses, motivos, strict=True)
        ],
        suficiente=n >= MESES_MINIMOS,
    )


def _descuentos_pct(sesion: Session, validos: list[_Mes]) -> Decimal:
    """Puntos de margen que se fueron en descuentos en los meses usados."""
    if not validos:
        return CERO
    ultimo = validos[-1].inicio
    periodo = Periodo(validos[0].inicio, Periodo.mes(ultimo.year, ultimo.month).hasta)
    margen = margen_contra_catalogo(sesion, Rango(Vista.TODO, periodo, None, False, ""))
    return -margen.diferencia_puntos


def venta_necesaria(
    gastos_mes: Decimal, margen_pct: Decimal, proporcion_sin_iva: Decimal
) -> Decimal | None:
    """Cuánto hay que vender (con IVA) para que la ganancia bruta cubra `gastos_mes`."""
    if margen_pct <= 0 or proporcion_sin_iva <= 0:
        return None
    return _pesos(gastos_mes * 100 / margen_pct / proporcion_sin_iva)


# --- Proyección -------------------------------------------------------------------


def crecimiento(fila: Supuestos, escenario: Escenario) -> Decimal:
    return {
        Escenario.CONSERVADOR: fila.crecimiento_conservador_pct,
        Escenario.BASE: fila.crecimiento_base_pct,
        Escenario.OPTIMISTA: fila.crecimiento_optimista_pct,
    }[escenario]


def proyectar(
    datos: Base,
    crecimiento_pct: Decimal,
    retiro: Decimal,
    reinversion: Decimal,
    meses: int = 12,
    desde: date | None = None,
) -> list[MesProyectado]:
    """Los próximos `meses` desde el mes en curso, con la caja mes a mes.

    Supone que lo fiado se cobra dentro del mismo mes: con la cartera de Everest, que se
    recoge en unas tres semanas, el error es de días, no de meses.
    """
    inicio = (desde or hoy()).replace(day=1)
    factor = 1 + crecimiento_pct / 100
    gastos_mes = datos.gastos_fijos + datos.gastos_fijos_adicionales
    vivir = gastos_mes + retiro + reinversion
    caja = datos.caja_hoy
    salida = []
    for k in range(meses):
        mes = sumar_meses(inicio, k)
        indice = datos.indices[mes.month - 1]
        vendido = _pesos(datos.base_mensual * indice * Decimal(math.pow(factor, k + 1)))
        ganancia = _pesos(vendido * datos.proporcion_sin_iva * datos.margen_bruto_pct / 100)
        costo = _pesos(vendido * datos.proporcion_sin_iva) - ganancia
        operativa = ganancia - gastos_mes
        if caja is not None:
            caja = caja + operativa - retiro - reinversion
        salida.append(
            MesProyectado(
                mes=mes.strftime("%Y-%m"),
                indice=indice,
                vendido=vendido,
                costo=costo,
                ganancia_bruta=ganancia,
                gastos=gastos_mes,
                ganancia_operativa=operativa,
                cubre_vivir_pct=porcentaje(ganancia, vivir) if vivir else None,
                caja_al_cierre=caja,
            )
        )
    return salida
