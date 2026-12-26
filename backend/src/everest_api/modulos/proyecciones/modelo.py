"""El modelo de proyección: un solo cálculo para Proyecciones e Inteligencia.

1. Se toma la historia mes a mes y se descartan los meses que la dañarían: el mes en
   curso, el primer mes si arrancó a medias y los meses atípicos.
2. La venta de un mes normal se descompone en impulsores: clientes que compran (sin
   temporada), compras por cliente y ticket promedio. Cada uno vale la mediana de los
   últimos 6 meses usados, salvo que la administración lo ajuste con una justificación.
3. La tendencia sale de una recta de mínimos cuadrados sobre el logaritmo de la venta sin
   temporada, y su error da los escenarios: el conservador es el percentil 10 del
   intervalo de predicción y el optimista el 90.
4. Un mes futuro vende la base por su índice de temporada, crecida a la tendencia.

Los índices salen de los datos propios cuando hay dos años completos; antes se usan los
del comercio textil colombiano (RF-104), con los picos de mayo y diciembre.
"""

import math
import statistics
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from everest_api.core.errores import ErrorDeNegocio
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.estadisticas.periodo import Rango, Vista, primera_venta, sumar_meses
from everest_api.modulos.estadisticas.productos import margen_contra_catalogo
from everest_api.modulos.finanzas import resultado
from everest_api.modulos.finanzas.resultado import CERO, Periodo, porcentaje
from everest_api.modulos.gastos import servicio as gastos
from everest_api.modulos.nucleo import auditoria
from everest_api.modulos.proyecciones import estadistica
from everest_api.modulos.proyecciones.esquemas import (
    AjusteImpulsorCrear,
    AjusteImpulsorHistorial,
    AjusteVigente,
    Base,
    ClaveImpulsor,
    FuenteIndices,
    Impulsor,
    MesDelModelo,
    MesEvaluado,
    MesProyectado,
    Precision,
    Regresion,
    Supuestos,
    SupuestosActualizar,
)
from everest_api.modulos.proyecciones.modelos import (
    AjusteImpulsor,
    ProyeccionRegistrada,
    SupuestosProyeccion,
)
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
MESES_MINIMOS = estadistica.MESES_MINIMOS
MESES_RECIENTES = 6
MESES_DE_PRUEBA = 6
# Un mes que, quitada la temporada, vende menos de la mitad o más del doble que la
# mediana no es representativo: un cierre por obra, una venta mayorista única
ATIPICO_BAJO, ATIPICO_ALTO = Decimal("0.5"), Decimal(2)
UNO = Decimal(1)
MIL = Decimal("0.001")

# Lo que se acepta como ajuste de cada impulsor
LIMITES = {
    ClaveImpulsor.CLIENTES: (Decimal("0.1"), Decimal(100000)),
    ClaveImpulsor.FRECUENCIA: (Decimal("0.1"), Decimal(30)),
    ClaveImpulsor.TICKET: (Decimal(1000), Decimal(1_000_000_000)),
    ClaveImpulsor.MARGEN: (Decimal(1), Decimal(95)),
    ClaveImpulsor.TENDENCIA: (Decimal(-10), Decimal(10)),
}
REDONDEO = {
    ClaveImpulsor.CLIENTES: Decimal("0.1"),
    ClaveImpulsor.FRECUENCIA: Decimal("0.01"),
    ClaveImpulsor.TICKET: UNO,
    ClaveImpulsor.MARGEN: Decimal("0.1"),
    ClaveImpulsor.TENDENCIA: Decimal("0.01"),
}


def _pesos(valor: Decimal) -> Decimal:
    return valor.quantize(UNO, ROUND_HALF_UP)


def _dec(valor: float, clave: ClaveImpulsor) -> Decimal:
    return Decimal(str(valor)).quantize(REDONDEO[clave], ROUND_HALF_UP)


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


# --- Ajustes de impulsores --------------------------------------------------------


def _ajustes_vigentes(sesion: Session) -> dict[ClaveImpulsor, AjusteImpulsor]:
    filas = sesion.scalars(select(AjusteImpulsor).where(AjusteImpulsor.retirado_en.is_(None)))
    return {f.impulsor: f for f in filas}


def _retirar(sesion: Session, clave: ClaveImpulsor, actor: UsuarioActual) -> AjusteImpulsor | None:
    fila = _ajustes_vigentes(sesion).get(clave)
    if fila is not None:
        fila.retirado_en = datetime.now(UTC)
        fila.retirado_por = actor.correo
        sesion.flush()
    return fila


def ajustar_impulsor(
    sesion: Session, clave: ClaveImpulsor, datos: AjusteImpulsorCrear, actor: UsuarioActual
) -> Base:
    minimo, maximo = LIMITES[clave]
    if not minimo <= datos.valor <= maximo:
        raise ErrorDeNegocio(f"El valor debe estar entre {minimo} y {maximo}")
    anterior = _retirar(sesion, clave, actor)
    fila = AjusteImpulsor(
        impulsor=clave,
        valor=datos.valor,
        justificacion=datos.justificacion.strip(),
        creado_por=actor.correo,
    )
    sesion.add(fila)
    sesion.flush()
    auditoria.registrar(
        sesion,
        entidad="AjusteImpulsor",
        entidad_id=fila.id,
        accion="CREAR",
        usuario_id=actor.id,
        usuario_correo=actor.correo,
        antes={"valor": str(anterior.valor)} if anterior else None,
        despues={"impulsor": clave.value, **datos.model_dump(mode="json")},
    )
    sesion.commit()
    return base(sesion)


def restablecer_impulsor(sesion: Session, clave: ClaveImpulsor, actor: UsuarioActual) -> Base:
    anterior = _retirar(sesion, clave, actor)
    if anterior is not None:
        auditoria.registrar(
            sesion,
            entidad="AjusteImpulsor",
            entidad_id=anterior.id,
            accion="RETIRAR",
            usuario_id=actor.id,
            usuario_correo=actor.correo,
            antes={"impulsor": clave.value, "valor": str(anterior.valor)},
        )
        sesion.commit()
    return base(sesion)


def historial_ajustes(sesion: Session) -> list[AjusteImpulsorHistorial]:
    filas = sesion.scalars(
        select(AjusteImpulsor).order_by(AjusteImpulsor.creado_en.desc()).limit(50)
    )
    return [AjusteImpulsorHistorial.model_validate(f) for f in filas]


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


@dataclass(frozen=True)
class _Ajuste:
    """Lo que sale de un tramo de historia, antes de los ajustes de la administración."""

    clientes: list[float]
    frecuencia: list[float]
    ticket: list[float]
    margen: list[float]
    regresion: Regresion | None

    def calculado(self, serie: list[float]) -> float:
        return estadistica.mediana(serie[-MESES_RECIENTES:]) or 0.0

    def desfase(self) -> float:
        """Meses entre el centro de la ventana reciente y el último mes usado."""
        return (min(len(self.clientes), MESES_RECIENTES) - 1) / 2

    def tendencia(self) -> float:
        return math.exp(self.regresion.pendiente) - 1 if self.regresion else 0.0

    def venta_normal(self) -> float:
        return (
            self.calculado(self.clientes)
            * self.calculado(self.frecuencia)
            * self.calculado(self.ticket)
        )


def _ajustar(validos: list[_Mes], indices: list[Decimal]) -> _Ajuste:
    clientes, frecuencia, ticket, margen, puntos = [], [], [], [], []
    for m in validos:
        indice = float(indices[m.inicio.month - 1])
        d = m.datos
        clientes.append(d.clientes / indice)
        if d.clientes:
            frecuencia.append(d.numero_ventas / d.clientes)
        if d.numero_ventas:
            ticket.append(float(d.ventas) / d.numero_ventas)
        margen.append(float(d.margen_bruto_pct))
        puntos.append((m.inicio, float(d.ventas) / indice))
    return _Ajuste(clientes, frecuencia, ticket, margen, estadistica.regresion(puntos))


def _impulsores(ajuste: _Ajuste, vigentes: dict[ClaveImpulsor, AjusteImpulsor]) -> list[Impulsor]:
    series = {
        ClaveImpulsor.CLIENTES: ajuste.clientes,
        ClaveImpulsor.FRECUENCIA: ajuste.frecuencia,
        ClaveImpulsor.TICKET: ajuste.ticket,
        ClaveImpulsor.MARGEN: ajuste.margen,
    }
    salida = []
    for clave in ClaveImpulsor:
        if clave is ClaveImpulsor.TENDENCIA:
            calculado = ajuste.tendencia() * 100
            serie: list[float] = []
            rango: tuple[float, float, float] | None = None
            if ajuste.regresion:
                bajo, alto = ajuste.regresion.intervalo_de_pendiente()
                rango = ((bajo - 1) * 100, calculado, (alto - 1) * 100)
        else:
            serie = series[clave]
            calculado = ajuste.calculado(serie)
            rango = (min(serie), statistics.median(serie), max(serie)) if serie else None
        fila = vigentes.get(clave)
        valor = _dec(calculado, clave)
        vigente = fila.valor.quantize(REDONDEO[clave]) if fila else valor
        minimo, mediana, maximo = (_dec(v, clave) for v in rango) if rango else (None,) * 3
        salida.append(
            Impulsor(
                clave=clave,
                calculado=valor,
                vigente=vigente,
                minimo=minimo,
                mediana=mediana,
                maximo=maximo,
                serie=[_dec(v, clave) for v in serie],
                ajuste=AjusteVigente(
                    valor=fila.valor,
                    justificacion=fila.justificacion,
                    usuario=fila.creado_por,
                    fecha=fila.creado_en,
                )
                if fila
                else None,
                fuera_de_rango=fila is not None
                and minimo is not None
                and maximo is not None
                and not minimo <= vigente <= maximo,
            )
        )
    return salida


def base(sesion: Session) -> Base:
    return _base_e_historia(sesion)[0]


def _base_e_historia(sesion: Session) -> tuple[Base, list[_Mes]]:
    meses = _historia(sesion)
    motivos = _validar(meses, primera_venta(sesion))
    usados = [m is None for m in motivos]
    indices, fuente = _indices(meses, usados)
    validos = [m for m, u in zip(meses, usados, strict=True) if u]

    vendido = sum((m.datos.ventas for m in validos), CERO)
    sin_iva = sum((m.datos.ventas - m.datos.iva for m in validos), CERO)
    n = len(validos)
    proporcion = (sin_iva / vendido).quantize(Decimal("0.0001")) if vendido else UNO

    ajuste = _ajustar(validos, indices)
    impulsores = _impulsores(ajuste, _ajustes_vigentes(sesion))
    v = {i.clave: i.vigente for i in impulsores}
    clientes = v[ClaveImpulsor.CLIENTES]
    frecuencia = v[ClaveImpulsor.FRECUENCIA]
    ticket = v[ClaveImpulsor.TICKET]
    margen = v[ClaveImpulsor.MARGEN]

    fila = _fila_supuestos(sesion)
    fijos = gastos.total_fijos(sesion)
    adicionales = fila.gastos_fijos_adicionales
    regresion = ajuste.regresion
    datos = Base(
        base_mensual=_pesos(clientes * frecuencia * ticket),
        meses_usados=n,
        margen_bruto_pct=margen,
        proporcion_sin_iva=proporcion,
        descuentos_pct=_descuentos_pct(sesion, validos),
        ticket_promedio=ticket,
        ventas_por_mes=(clientes * frecuencia).quantize(Decimal("0.1")),
        clientes_por_mes=clientes,
        dias_con_ventas_por_mes=Decimal(sum(m.dias_con_ventas for m in validos) / n).quantize(
            Decimal("0.1")
        )
        if n
        else CERO,
        tendencia_mensual_pct=v[ClaveImpulsor.TENDENCIA],
        error_estandar_pct=Decimal(str((math.exp(regresion.error_estandar) - 1) * 100)).quantize(
            Decimal("0.1")
        )
        if regresion
        else None,
        gastos_fijos=fijos,
        gastos_fijos_adicionales=adicionales,
        punto_de_equilibrio=venta_necesaria(fijos + adicionales, margen, proporcion),
        ventas_objetivo=venta_necesaria(
            fijos + adicionales + fila.retiro_mensual + fila.reinversion_mensual,
            margen,
            proporcion,
        ),
        caja_hoy=caja_hoy(sesion, fila),
        indices=indices,
        fuente_indices=fuente,
        impulsores=impulsores,
        meses=[
            MesDelModelo(
                mes=m.inicio.strftime("%Y-%m"),
                ventas=m.datos.ventas,
                numero_ventas=m.datos.numero_ventas,
                clientes=m.datos.clientes,
                margen_bruto_pct=m.datos.margen_bruto_pct,
                indice=indices[m.inicio.month - 1],
                usado=motivo is None,
                motivo=motivo,
            )
            for m, motivo in zip(meses, motivos, strict=True)
        ],
        suficiente=n >= MESES_MINIMOS,
    )
    datos._regresion = regresion
    datos._ultimo_usado = validos[-1].inicio if validos else None
    datos._desfase = ajuste.desfase()
    return datos, validos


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


def _meses(datos: Base, mes: date) -> float:
    """Meses de tendencia que se le aplican a la venta base para llegar a `mes`."""
    if datos._ultimo_usado is None:
        return 0.0
    distancia = estadistica.numero_de_mes(mes) - estadistica.numero_de_mes(datos._ultimo_usado)
    return distancia + datos._desfase


def _banda(regresion: Regresion | None, mes: date) -> tuple[float, float]:
    return regresion.banda(mes) if regresion else (1.0, 1.0)


def proyectar(
    datos: Base,
    retiro: Decimal,
    reinversion: Decimal,
    meses: int = 12,
    desde: date | None = None,
) -> list[MesProyectado]:
    """Los próximos `meses` desde el mes en curso, con la caja mes a mes (escenario base).

    Supone que lo vendido a crédito se cobra dentro del mismo mes: con la cartera de
    Everest, que se recoge en unas tres semanas, el error es de días, no de meses.
    """
    inicio = (desde or hoy()).replace(day=1)
    factor = 1 + datos.tendencia_mensual_pct / 100
    gastos_mes = datos.gastos_fijos + datos.gastos_fijos_adicionales
    objetivo = gastos_mes + retiro + reinversion
    caja = datos.caja_hoy
    salida = []
    for k in range(meses):
        mes = sumar_meses(inicio, k)
        indice = datos.indices[mes.month - 1]
        ventas = _pesos(datos.base_mensual * indice * Decimal(math.pow(factor, _meses(datos, mes))))
        bajo, alto = _banda(datos._regresion, mes)
        utilidad = _pesos(ventas * datos.proporcion_sin_iva * datos.margen_bruto_pct / 100)
        costo = _pesos(ventas * datos.proporcion_sin_iva) - utilidad
        operacional = utilidad - gastos_mes
        if caja is not None:
            caja = caja + operacional - retiro - reinversion
        salida.append(
            MesProyectado(
                mes=mes.strftime("%Y-%m"),
                indice=indice,
                ventas=ventas,
                ventas_conservador=_pesos(ventas * Decimal(str(bajo))),
                ventas_optimista=_pesos(ventas * Decimal(str(alto))),
                costo=costo,
                utilidad_bruta=utilidad,
                gastos=gastos_mes,
                utilidad_operacional=operacional,
                cobertura_objetivo_pct=porcentaje(utilidad, objetivo) if objetivo else None,
                caja_al_cierre=caja,
            )
        )
    return salida


# --- Precisión --------------------------------------------------------------------


def _error(proyectado: Decimal, real: Decimal) -> Decimal | None:
    return porcentaje(abs(proyectado - real), real) if real else None


def _evaluado(
    mes: str, ventas: Decimal, bajo: Decimal, alto: Decimal, real: Decimal | None, ajustes: bool
) -> MesEvaluado:
    return MesEvaluado(
        mes=mes,
        proyectado=ventas,
        conservador=bajo,
        optimista=alto,
        real=real,
        error_pct=_error(ventas, real) if real is not None else None,
        dentro_del_rango=bajo <= real <= alto if real is not None else None,
        con_ajustes=ajustes,
    )


def _prueba_historica(validos: list[_Mes], indices: list[Decimal]) -> list[MesEvaluado]:
    """Proyecta cada uno de los últimos meses solo con los meses anteriores a él.

    Usa los impulsores calculados, sin ajustes: mide el método, no las decisiones.
    """
    salida = []
    for j in range(max(MESES_MINIMOS, len(validos) - MESES_DE_PRUEBA), len(validos)):
        previos, objetivo = validos[:j], validos[j]
        ajuste = _ajustar(previos, indices)
        distancia = (
            estadistica.numero_de_mes(objetivo.inicio)
            - estadistica.numero_de_mes(previos[-1].inicio)
            + ajuste.desfase()
        )
        indice = float(indices[objetivo.inicio.month - 1])
        venta = ajuste.venta_normal() * indice * (1 + ajuste.tendencia()) ** distancia
        bajo, alto = _banda(ajuste.regresion, objetivo.inicio)
        salida.append(
            _evaluado(
                objetivo.inicio.strftime("%Y-%m"),
                _pesos(Decimal(str(venta))),
                _pesos(Decimal(str(venta * bajo))),
                _pesos(Decimal(str(venta * alto))),
                objetivo.datos.ventas,
                False,
            )
        )
    return salida


def _precision(evaluados: list[MesEvaluado]) -> Decimal | None:
    errores = [e.error_pct for e in evaluados if e.error_pct is not None]
    if not errores:
        return None
    return max(CERO, 100 - sum(errores, CERO) / len(errores)).quantize(Decimal("0.1"))


def registrar_mes_en_curso(sesion: Session, datos: Base) -> None:
    """Fija la proyección del mes en curso la primera vez que se consulta en ese mes."""
    inicio = hoy().replace(day=1)
    if sesion.scalar(select(ProyeccionRegistrada.id).where(ProyeccionRegistrada.mes == inicio)):
        return
    if not datos.suficiente:
        return
    mes = proyectar(datos, CERO, CERO, meses=1, desde=inicio)[0]
    sesion.add(
        ProyeccionRegistrada(
            mes=inicio,
            ventas=mes.ventas,
            conservador=mes.ventas_conservador,
            optimista=mes.ventas_optimista,
            con_ajustes=any(i.ajuste for i in datos.impulsores),
        )
    )
    sesion.commit()


def precision(sesion: Session) -> Precision:
    datos, validos = _base_e_historia(sesion)
    registrar_mes_en_curso(sesion, datos)
    prueba = _prueba_historica(validos, datos.indices)
    reales = {m.mes: m.ventas for m in datos.meses}
    actual = hoy().strftime("%Y-%m")
    registradas = [
        _evaluado(
            f.mes.strftime("%Y-%m"),
            f.ventas,
            f.conservador,
            f.optimista,
            reales.get(f.mes.strftime("%Y-%m")) if f.mes.strftime("%Y-%m") != actual else None,
            f.con_ajustes,
        )
        for f in sesion.scalars(
            select(ProyeccionRegistrada).order_by(ProyeccionRegistrada.mes.desc()).limit(12)
        )
    ]
    con_rango = [e for e in prueba if e.dentro_del_rango is not None]
    return Precision(
        prueba_historica=prueba,
        precision_historica_pct=_precision(prueba),
        cobertura_historica_pct=porcentaje(
            Decimal(sum(1 for e in con_rango if e.dentro_del_rango)), Decimal(len(con_rango))
        )
        if con_rango
        else None,
        registradas=registradas,
        precision_registrada_pct=_precision(registradas),
    )
