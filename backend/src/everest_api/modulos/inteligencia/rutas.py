"""Inteligencia de negocio: simular antes de decidir (pantalla 11).

Todo es de solo lectura: se puede mover cualquier barrita sin cambiar un dato.
"""

from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.inteligencia import recomendaciones as panel
from everest_api.modulos.inteligencia import servicio
from everest_api.modulos.inteligencia.esquemas import (
    CambioDePrecio,
    ClientaPorCobrar,
    ClientaPorRecuperar,
    ClientasNecesarias,
    CompararProveedor,
    CostoDeAgotarse,
    CuantoPuedoSacar,
    CupoSugerido,
    PedirPrestado,
    Prudencia,
    PuntoDePartida,
    Recomendacion,
    RecuperarDormidas,
    SubenLosCostos,
)

router = APIRouter(
    prefix="/api/inteligencia",
    tags=["inteligencia"],
    dependencies=[
        Depends(requiere_permiso("inteligencia.simular")),
        Depends(requiere_permiso("costos.ver")),
    ],
)

Pesos = Annotated[Decimal, Query(ge=0, le=10_000_000_000)]
Porcentaje = Annotated[Decimal, Query(ge=0, le=100)]


@router.get("/punto-de-partida")
def punto_de_partida(sesion: SesionBD) -> PuntoDePartida:
    return servicio.punto_de_partida(sesion)


@router.get("/simuladores/clientas-necesarias")
def clientas_necesarias(sesion: SesionBD, meta: Pesos) -> ClientasNecesarias:
    return servicio.clientas_necesarias(sesion, meta)


@router.get("/simuladores/dormidas")
def dormidas(
    sesion: SesionBD, vuelven: Annotated[int, Query(ge=0, le=10_000)] = 5
) -> RecuperarDormidas:
    return servicio.recuperar_dormidas(sesion, vuelven)


@router.get("/simuladores/proveedor")
def proveedor(
    sesion: SesionBD,
    descuento_pct: Porcentaje,
    dias_entrega: Annotated[int, Query(ge=0, le=180)],
    flete_pct: Porcentaje,
    dias_actual: Annotated[
        int | None, Query(ge=0, le=180, description="Solo si no hay órdenes para medirlo")
    ] = None,
) -> CompararProveedor:
    return servicio.comparar_proveedor(sesion, descuento_pct, dias_entrega, flete_pct, dias_actual)


@router.get("/simuladores/agotados")
def agotados(
    sesion: SesionBD, unidades_extra: Annotated[int, Query(ge=0, le=100)] = 0
) -> CostoDeAgotarse:
    return servicio.costo_de_agotarse(sesion, unidades_extra)


@router.get("/simuladores/cupos")
def cupos(sesion: SesionBD, prudencia: Prudencia = Prudencia.NORMAL) -> list[CupoSugerido]:
    return servicio.cupos(sesion, prudencia)


@router.get("/simuladores/retiro")
def retiro(sesion: SesionBD, retiro_mensual: Pesos) -> CuantoPuedoSacar:
    return servicio.cuanto_puedo_sacar(sesion, retiro_mensual)


@router.get("/simuladores/costos")
def costos(
    sesion: SesionBD, aumento_pct: Annotated[Decimal, Query(ge=-50, le=200)]
) -> SubenLosCostos:
    return servicio.suben_los_costos(sesion, aumento_pct)


@router.get("/simuladores/prestamo")
def prestamo(
    sesion: SesionBD,
    monto: Annotated[Decimal, Query(gt=0, le=10_000_000_000)],
    interes_mensual_pct: Annotated[Decimal, Query(ge=0, le=50)],
    meses: Annotated[int, Query(ge=1, le=120)],
    vueltas: Annotated[int, Query(ge=1, le=24, description="Veces que se vende esa mercancía")] = 1,
) -> PedirPrestado:
    return servicio.pedir_prestado(sesion, monto, interes_mensual_pct, meses, vueltas)


# --- Qué hacer esta semana --------------------------------------------------------


@router.get("/recomendaciones")
def recomendaciones(sesion: SesionBD) -> list[Recomendacion]:
    return panel.recomendaciones(sesion)


@router.get("/cobrar-hoy")
def cobrar_hoy(sesion: SesionBD) -> list[ClientaPorCobrar]:
    return panel.cobrar_hoy(sesion)


@router.get("/clientas-por-recuperar")
def clientas_por_recuperar(sesion: SesionBD) -> list[ClientaPorRecuperar]:
    return panel.clientas_por_recuperar(sesion)


@router.get("/cambios-de-precio")
def cambios_de_precio(sesion: SesionBD) -> list[CambioDePrecio]:
    return panel.cambios_de_precio(sesion)
