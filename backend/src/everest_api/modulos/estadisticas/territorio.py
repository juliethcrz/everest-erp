"""Dónde está el negocio y hacia dónde crecer (indicadores 34 a 38).

La pantalla pinta el mapa de Colombia por departamentos y, al entrar a uno, sus
municipios. Aquí van las cifras que colorean el mapa; la geometría la pone el frontend.
"""

import math
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from everest_api.modulos.estadisticas.comun import VALIDA, describir, en, redondo
from everest_api.modulos.estadisticas.esquemas import (
    DepartamentoEstadistica,
    MunicipioEstadistica,
    MunicipioSinTocar,
    TerritorioEstadistica,
)
from everest_api.modulos.estadisticas.periodo import Rango
from everest_api.modulos.finanzas.resultado import CERO, porcentaje
from everest_api.modulos.terceros.modelos import Tercero
from everest_api.modulos.territorio.modelos import Departamento, Municipio
from everest_api.modulos.ventas.modelos import DevolucionVenta, Venta

RADIO_VECINOS_KM = 60
MAXIMO_VECINOS = 8
RADIO_TIERRA_KM = 6371.0


def distancia_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distancia en línea recta sobre la Tierra (fórmula del haversine)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * RADIO_TIERRA_KM * math.asin(math.sqrt(a))


def territorio(sesion: Session, rango: Rango) -> TerritorioEstadistica:
    devuelto = (
        select(DevolucionVenta.venta_id, func.sum(DevolucionVenta.valor).label("valor"))
        .group_by(DevolucionVenta.venta_id)
        .subquery()
    )
    neto = Venta.total - func.coalesce(devuelto.c.valor, 0)
    filas = sesion.execute(
        select(
            Municipio.codigo,
            Municipio.nombre,
            Municipio.departamento_codigo,
            Departamento.nombre,
            Municipio.latitud,
            Municipio.longitud,
            func.count(func.distinct(Venta.cliente_id)),
            func.count(Venta.id),
            func.sum(neto),
        )
        .select_from(Venta)
        .outerjoin(devuelto, devuelto.c.venta_id == Venta.id)
        .join(Tercero, Tercero.id == Venta.cliente_id)
        .join(Municipio, Municipio.codigo == Tercero.municipio_codigo)
        .join(Departamento, Departamento.codigo == Municipio.departamento_codigo)
        .where(VALIDA, *en(rango.periodo))
        .group_by(Municipio.codigo, Departamento.nombre)
        .order_by(func.sum(neto).desc())
    ).all()
    total = sum((f[8] for f in filas), CERO)

    municipios = [
        MunicipioEstadistica(
            codigo=codigo,
            nombre=nombre,
            departamento_codigo=depto_codigo,
            departamento=depto,
            latitud=lat,
            longitud=lon,
            clientas=clientas,
            numero_ventas=n,
            ventas=ventas,
            participacion_pct=porcentaje(ventas, total),
            ticket_promedio=redondo(ventas / n) if n else CERO,
        )
        for codigo, nombre, depto_codigo, depto, lat, lon, clientas, n, ventas in filas
    ]

    total_por_depto = dict(
        sesion.execute(
            select(Municipio.departamento_codigo, func.count()).group_by(
                Municipio.departamento_codigo
            )
        ).all()
    )
    acumulado: dict[str, list[Decimal]] = defaultdict(lambda: [CERO, CERO, CERO, CERO])
    nombres: dict[str, str] = {}
    for m in municipios:
        fila = acumulado[m.departamento_codigo]
        nombres[m.departamento_codigo] = m.departamento
        for i, valor in enumerate((Decimal(m.clientas), Decimal(m.numero_ventas), m.ventas)):
            fila[i] += valor
        fila[3] += 1
    departamentos = sorted(
        (
            DepartamentoEstadistica(
                codigo=codigo,
                nombre=nombres[codigo],
                clientas=int(c),
                numero_ventas=int(n),
                ventas=v,
                participacion_pct=porcentaje(v, total),
                ticket_promedio=redondo(v / n) if n else CERO,
                municipios_con_ventas=int(m),
                total_municipios=total_por_depto.get(codigo, 0),
            )
            for codigo, (c, n, v, m) in acumulado.items()
        ),
        key=lambda d: d.ventas,
        reverse=True,
    )

    sin_municipio = sesion.scalar(
        select(func.count()).where(
            Tercero.es_cliente.is_(True),
            Tercero.activo.is_(True),
            Tercero.municipio_codigo.is_(None),
        )
    )
    return TerritorioEstadistica(
        periodo=describir(rango),
        ventas=total,
        departamentos_con_ventas=len(departamentos),
        total_departamentos=sesion.scalar(select(func.count()).select_from(Departamento)) or 0,
        municipios_con_ventas=len(municipios),
        total_municipios=sum(total_por_depto.values()),
        clientas_sin_municipio=sin_municipio or 0,
        departamentos=departamentos,
        municipios=municipios,
        vecinos_sin_tocar=_vecinos_sin_tocar(sesion, municipios),
    )


def _vecinos_sin_tocar(
    sesion: Session, con_ventas: list[MunicipioEstadistica]
) -> list[MunicipioSinTocar]:
    """Municipios cercanos a donde ya se vende y donde todavía no hay ni una clienta.

    Es el crecimiento más barato: quedan en la misma ruta de entrega.
    """
    if not con_ventas:
        return []
    con_clientas = set(
        sesion.scalars(
            select(Tercero.municipio_codigo)
            .where(Tercero.es_cliente.is_(True), Tercero.municipio_codigo.is_not(None))
            .distinct()
        )
    )
    candidatos = sesion.execute(
        select(
            Municipio.codigo,
            Municipio.nombre,
            Departamento.nombre,
            Municipio.latitud,
            Municipio.longitud,
        ).join(Departamento, Departamento.codigo == Municipio.departamento_codigo)
    ).all()
    vecinos = []
    for codigo, nombre, depto, lat, lon in candidatos:
        if codigo in con_clientas:
            continue
        cercano, km = min(
            (
                (
                    m.nombre,
                    distancia_km(float(lat), float(lon), float(m.latitud), float(m.longitud)),
                )
                for m in con_ventas
            ),
            key=lambda par: par[1],
        )
        if km <= RADIO_VECINOS_KM:
            vecinos.append(
                MunicipioSinTocar(
                    codigo=codigo,
                    nombre=nombre,
                    departamento=depto,
                    latitud=lat,
                    longitud=lon,
                    cerca_de=cercano,
                    distancia_km=Decimal(km).quantize(Decimal("0.1")),
                )
            )
    vecinos.sort(key=lambda v: v.distancia_km)
    return vecinos[:MAXIMO_VECINOS]
