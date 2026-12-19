"""Quién compra, quién se va y qué hacer con cada una."""

import statistics
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import extract, func, select
from sqlalchemy.orm import Session

from everest_api.modulos.cartera.modelos import Abono, CuentaPorCobrar, ReciboPago
from everest_api.modulos.clientes import metricas, rfm
from everest_api.modulos.clientes.esquemas import SegmentoRFM
from everest_api.modulos.estadisticas.comun import VALIDA, describir, redondo
from everest_api.modulos.estadisticas.esquemas import (
    ClientaDetalle,
    Clientas,
    Cohorte,
    Concentracion,
    GrupoRFM,
    Movimiento,
    OrdenClientas,
    ValorDeVida,
)
from everest_api.modulos.estadisticas.periodo import Rango, sumar_meses
from everest_api.modulos.finanzas.resultado import BOGOTA, CERO, porcentaje
from everest_api.modulos.tablero.servicio import hoy
from everest_api.modulos.terceros.modelos import Tercero
from everest_api.modulos.territorio.modelos import Municipio
from everest_api.modulos.ventas.modelos import DevolucionVenta, Venta

DIAS_PARA_PERDERSE = 90
MESES_COHORTE = 12
ACCIONES = {
    SegmentoRFM.CAMPEONES: "Avisarles primero de lo nuevo y cuidarlas",
    SegmentoRFM.LEALES: "Mantener el contacto sin saturarlas",
    SegmentoRFM.POTENCIALES: "Buscar la segunda compra",
    SegmentoRFM.EN_RIESGO: "Escribirles esta semana: todavía te tienen presente",
    SegmentoRFM.PERDIDOS: "Campaña de reactivación con una razón concreta para volver",
}


@dataclass
class _Historia:
    """Las compras de una clienta en orden: fecha local y valor neto."""

    compras: list[tuple[date, Decimal]] = field(default_factory=list)

    @property
    def intervalos(self) -> list[int]:
        fechas = [c[0] for c in self.compras]
        return [(b - a).days for a, b in zip(fechas, fechas[1:], strict=False)]

    @property
    def vuelve_cada(self) -> int | None:
        intervalos = self.intervalos
        return round(statistics.fmean(intervalos)) if intervalos else None


def historias(sesion: Session, hasta: datetime | None = None) -> dict[uuid.UUID, _Historia]:
    devuelto = (
        select(DevolucionVenta.venta_id, func.sum(DevolucionVenta.valor).label("valor"))
        .group_by(DevolucionVenta.venta_id)
        .subquery()
    )
    consulta = (
        select(Venta.cliente_id, Venta.fecha, Venta.total - func.coalesce(devuelto.c.valor, 0))
        .outerjoin(devuelto, devuelto.c.venta_id == Venta.id)
        .where(VALIDA)
        .order_by(Venta.fecha)
    )
    if hasta is not None:
        consulta = consulta.where(Venta.fecha < hasta)
    salida: dict[uuid.UUID, _Historia] = defaultdict(_Historia)
    for cliente_id, fecha, valor in sesion.execute(consulta):
        salida[cliente_id].compras.append((fecha.astimezone(BOGOTA).date(), valor))
    return salida


def dias_de_pago(
    sesion: Session, desde: datetime | None = None, hasta: datetime | None = None
) -> dict[uuid.UUID, Decimal]:
    """Cuántos días tarda cada clienta en pagar lo fiado, ponderado por el valor abonado.

    Un abono de $500.000 a los 40 días pesa más que uno de $20.000 a los 5.
    """
    dias = extract("epoch", Abono.fecha - Venta.fecha) / 86400
    consulta = (
        select(
            CuentaPorCobrar.cliente_id,
            func.sum(Abono.valor * dias) / func.sum(Abono.valor),
        )
        .join(ReciboPago, ReciboPago.id == Abono.recibo_id)
        .join(CuentaPorCobrar, CuentaPorCobrar.id == Abono.cuenta_id)
        .join(Venta, Venta.id == CuentaPorCobrar.venta_id)
        .where(ReciboPago.eliminado_en.is_(None))
        .group_by(CuentaPorCobrar.cliente_id)
    )
    if desde is not None:
        consulta = consulta.where(Abono.fecha >= desde)
    if hasta is not None:
        consulta = consulta.where(Abono.fecha < hasta)
    return {cid: Decimal(d) for cid, d in sesion.execute(consulta)}


def _movimiento(todas: dict[uuid.UUID, _Historia], rango: Rango) -> Movimiento:
    desde, hasta = rango.periodo.desde, min(rango.periodo.hasta, hoy())
    nuevas = recurrentes = 0
    ventas_nuevas = ventas_recurrentes = valor_perdidas = CERO
    perdidas: set[uuid.UUID] = set()
    for cliente_id, historia in todas.items():
        en_periodo = [v for d, v in historia.compras if desde <= d <= hasta]
        if en_periodo:
            if historia.compras[0][0] >= desde:
                nuevas += 1
                ventas_nuevas += sum(en_periodo, CERO)
            else:
                recurrentes += 1
                ventas_recurrentes += sum(en_periodo, CERO)
        # Se pierde el día que cumple 90 días sin volver
        fechas = [d for d, _ in historia.compras]
        for i, compra in enumerate(fechas):
            siguiente = fechas[i + 1] if i + 1 < len(fechas) else None
            perdida = compra + timedelta(days=DIAS_PARA_PERDERSE)
            sin_volver = siguiente is None or siguiente > perdida
            if sin_volver and desde <= perdida <= hasta and cliente_id not in perdidas:
                perdidas.add(cliente_id)
                valor_perdidas += sum((v for d, v in historia.compras if d <= compra), CERO)
    return Movimiento(
        nuevas=nuevas,
        ventas_nuevas=ventas_nuevas,
        recurrentes=recurrentes,
        ventas_recurrentes=ventas_recurrentes,
        perdidas=len(perdidas),
        valor_historico_perdidas=valor_perdidas,
        balance=nuevas - len(perdidas),
    )


def _segmentos(
    sesion: Session,
) -> tuple[dict[uuid.UUID, metricas.Agregado], dict[uuid.UUID, SegmentoRFM]]:
    agregados = metricas.agregados(sesion)
    return agregados, {
        cid: rfm.segmentar(a.dias_desde_ultima, a.compras_ultimo_anio)
        for cid, a in agregados.items()
    }


def _grupos(
    agregados: dict[uuid.UUID, metricas.Agregado],
    segmentos: dict[uuid.UUID, SegmentoRFM],
    todas: dict[uuid.UUID, _Historia],
) -> list[GrupoRFM]:
    salida = []
    for segmento, accion in ACCIONES.items():
        miembros = [cid for cid, s in segmentos.items() if s == segmento]
        if not miembros:
            continue
        ritmos = [r for cid in miembros if (r := todas[cid].vuelve_cada) is not None]
        salida.append(
            GrupoRFM(
                segmento=segmento,
                clientas=len(miembros),
                valor=sum((agregados[c].total for c in miembros), CERO),
                ganancia=sum((agregados[c].ganancia for c in miembros), CERO),
                vuelven_cada_dias=round(statistics.fmean(ritmos)) if ritmos else None,
                accion=accion,
            )
        )
    return salida


def _cohortes(
    todas: dict[uuid.UUID, _Historia], ultimo_mes: date
) -> tuple[list[Cohorte], Decimal | None]:
    """De las que llegaron cada mes, qué porcentaje volvió a comprar k meses después."""

    def indice(d: date) -> int:
        return d.year * 12 + d.month

    limite = indice(ultimo_mes)
    primero = indice(sumar_meses(ultimo_mes, -(MESES_COHORTE - 1)))
    llegadas: dict[int, list[set[int]]] = defaultdict(list)
    for historia in todas.values():
        llegada = indice(historia.compras[0][0])
        if primero <= llegada <= limite:
            llegadas[llegada].append({indice(d) for d, _ in historia.compras})

    cohortes = []
    retenidas_6 = base_6 = 0
    for mes in range(primero, limite + 1):
        grupo = llegadas.get(mes, [])
        if not grupo:
            continue
        retencion: list[Decimal | None] = []
        for k in range(MESES_COHORTE):
            if mes + k > limite:
                retencion.append(None)
                continue
            volvieron = sum(1 for meses in grupo if mes + k in meses)
            retencion.append(porcentaje(Decimal(volvieron), Decimal(len(grupo))))
            if k == 6:
                retenidas_6 += volvieron
                base_6 += len(grupo)
        anio, m = divmod(mes - 1, 12)
        cohortes.append(
            Cohorte(mes=f"{anio}-{m + 1:02d}", nuevas=len(grupo), retencion_pct=retencion)
        )
    seis = porcentaje(Decimal(retenidas_6), Decimal(base_6)) if base_6 else None
    return cohortes, seis


def _valor_de_vida(
    agregados: dict[uuid.UUID, metricas.Agregado], todas: dict[uuid.UUID, _Historia]
) -> ValorDeVida:
    n = len(agregados)
    intervalos = [i for h in todas.values() for i in h.intervalos]
    limite = (
        round(statistics.quantiles(intervalos, n=10, method="inclusive")[7])
        if len(intervalos) >= 5
        else None
    )
    return ValorDeVida(
        clientas_con_compras=n,
        valor_promedio=redondo(sum((a.total for a in agregados.values()), CERO) / n) if n else CERO,
        ganancia_promedio=redondo(sum((a.ganancia for a in agregados.values()), CERO) / n)
        if n
        else CERO,
        compras_promedio=(Decimal(sum(a.numero_compras for a in agregados.values())) / n).quantize(
            Decimal("0.1")
        )
        if n
        else CERO,
        dias_entre_compras=round(statistics.fmean(intervalos)) if intervalos else None,
        dias_limite_regreso=limite,
    )


def _concentracion(
    sesion: Session, todas: dict[uuid.UUID, _Historia], rango: Rango
) -> Concentracion:
    desde, hasta = rango.periodo.desde, rango.periodo.hasta
    por_clienta = {
        cid: total
        for cid, h in todas.items()
        if (total := sum((v for d, v in h.compras if desde <= d <= hasta), CERO)) > 0
    }
    total = sum(por_clienta.values(), CERO)
    orden = sorted(por_clienta.values(), reverse=True)
    municipios = dict(
        sesion.execute(
            select(Tercero.id, Municipio.nombre)
            .join(Municipio, Municipio.codigo == Tercero.municipio_codigo)
            .where(Tercero.id.in_(list(por_clienta)))
        ).all()
    )
    por_municipio: dict[str, Decimal] = defaultdict(lambda: CERO)
    for cid, valor in por_clienta.items():
        if cid in municipios:
            por_municipio[municipios[cid]] += valor
    principal = max(por_municipio, key=lambda m: por_municipio[m]) if por_municipio else None
    return Concentracion(
        top_5_pct=porcentaje(sum(orden[:5], CERO), total),
        top_20_pct=porcentaje(sum(orden[:20], CERO), total),
        municipio_principal=principal,
        municipio_principal_pct=porcentaje(por_municipio[principal], total) if principal else None,
    )


def clientas(sesion: Session, rango: Rango) -> Clientas:
    todas = historias(sesion)
    agregados, segmentos = _segmentos(sesion)
    cohortes, seis = _cohortes(todas, rango.periodo.hasta.replace(day=1))
    return Clientas(
        periodo=describir(rango),
        movimiento=_movimiento(todas, rango),
        grupos=_grupos(agregados, segmentos, todas),
        cohortes=cohortes,
        retencion_6_meses_pct=seis,
        valor_de_vida=_valor_de_vida(agregados, todas),
        concentracion=_concentracion(sesion, todas, rango),
    )


def _vendido_sin_iva(sesion: Session) -> dict[uuid.UUID, Decimal]:
    """Lo que compró cada clienta sin IVA y neto de devoluciones: la base de su margen."""
    devuelto = (
        select(
            DevolucionVenta.venta_id,
            func.sum(DevolucionVenta.valor - DevolucionVenta.iva).label("base"),
        )
        .group_by(DevolucionVenta.venta_id)
        .subquery()
    )
    filas = sesion.execute(
        select(
            Venta.cliente_id,
            func.sum(Venta.total - Venta.iva - func.coalesce(devuelto.c.base, 0)),
        )
        .outerjoin(devuelto, devuelto.c.venta_id == Venta.id)
        .where(VALIDA)
        .group_by(Venta.cliente_id)
    ).all()
    return dict(filas)


def detalle(
    sesion: Session, orden: OrdenClientas, limite: int, desplazamiento: int
) -> tuple[list[ClientaDetalle], int]:
    """Quién deja más plata y quién paga mejor: no es lo mismo que quién compra más."""
    todas = historias(sesion)
    agregados, segmentos = _segmentos(sesion)
    pagos = dias_de_pago(sesion)
    bases = _vendido_sin_iva(sesion)
    personas = {
        t.id: t for t in sesion.scalars(select(Tercero).where(Tercero.id.in_(list(agregados))))
    }
    filas = []
    for cid, agregado in agregados.items():
        persona = personas[cid]
        filas.append(
            ClientaDetalle(
                cliente_id=cid,
                nombre=persona.nombre,
                municipio=persona.municipio.nombre if persona.municipio else None,
                ha_comprado=agregado.total,
                ganancia=agregado.ganancia,
                margen_pct=porcentaje(agregado.ganancia, bases.get(cid, CERO)),
                compras=agregado.numero_compras,
                paga_en_dias=round(pagos[cid]) if cid in pagos else None,
                vuelve_cada_dias=todas[cid].vuelve_cada,
                segmento=segmentos[cid],
            )
        )
    if orden == OrdenClientas.DIAS_DE_PAGO:
        # Primero las que más tardan; las que nunca han fiado van al final
        filas.sort(key=lambda f: (f.paga_en_dias is None, -(f.paga_en_dias or 0)))
    else:
        clave = {
            OrdenClientas.GANANCIA: lambda f: f.ganancia,
            OrdenClientas.COMPRAS: lambda f: f.ha_comprado,
            OrdenClientas.MARGEN: lambda f: f.margen_pct,
        }[orden]
        filas.sort(key=clave, reverse=True)
    return filas[desplazamiento : desplazamiento + limite], len(filas)
