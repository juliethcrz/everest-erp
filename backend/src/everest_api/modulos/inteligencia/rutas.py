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
    CapacidadDeRetiro,
    ClientePorCobrar,
    ClientePorRecuperar,
    ClientesNecesarios,
    CostoQuiebreInventario,
    CupoSugerido,
    EscenarioFinanciacion,
    EvaluacionProveedor,
    PerfilDeRiesgo,
    PuntoDePartida,
    ReactivacionInactivos,
    Recomendacion,
    SensibilidadCostos,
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


@router.get("/simuladores/clientes-necesarios")
def clientes_necesarios(sesion: SesionBD, meta: Pesos) -> ClientesNecesarios:
    return servicio.clientes_necesarios(sesion, meta)


@router.get("/simuladores/reactivacion")
def reactivacion(
    sesion: SesionBD, vuelven: Annotated[int, Query(ge=0, le=10_000)] = 5
) -> ReactivacionInactivos:
    return servicio.reactivacion_inactivos(sesion, vuelven)


@router.get("/simuladores/proveedor-alternativo")
def proveedor_alternativo(
    sesion: SesionBD,
    descuento_pct: Porcentaje,
    dias_entrega: Annotated[int, Query(ge=0, le=180)],
    flete_pct: Porcentaje,
    dias_actual: Annotated[
        int | None, Query(ge=0, le=180, description="Solo si no hay órdenes para medirlo")
    ] = None,
) -> EvaluacionProveedor:
    return servicio.evaluacion_proveedor(
        sesion, descuento_pct, dias_entrega, flete_pct, dias_actual
    )


@router.get("/simuladores/quiebre-inventario")
def quiebre_inventario(
    sesion: SesionBD, unidades_extra: Annotated[int, Query(ge=0, le=100)] = 0
) -> CostoQuiebreInventario:
    return servicio.costo_quiebre_inventario(sesion, unidades_extra)


@router.get("/simuladores/cupos-credito")
def cupos_credito(
    sesion: SesionBD, perfil: PerfilDeRiesgo = PerfilDeRiesgo.MODERADO
) -> list[CupoSugerido]:
    return servicio.cupos(sesion, perfil)


@router.get("/simuladores/capacidad-retiro")
def capacidad_retiro(sesion: SesionBD, retiro_mensual: Pesos) -> CapacidadDeRetiro:
    return servicio.capacidad_de_retiro(sesion, retiro_mensual)


@router.get("/simuladores/sensibilidad-costos")
def sensibilidad_costos(
    sesion: SesionBD, aumento_pct: Annotated[Decimal, Query(ge=-50, le=200)]
) -> SensibilidadCostos:
    return servicio.sensibilidad_costos(sesion, aumento_pct)


@router.get("/simuladores/financiacion")
def financiacion(
    sesion: SesionBD,
    monto: Annotated[Decimal, Query(gt=0, le=10_000_000_000)],
    interes_mensual_pct: Annotated[Decimal, Query(ge=0, le=50)],
    meses: Annotated[int, Query(ge=1, le=120)],
    rotaciones: Annotated[
        int, Query(ge=1, le=24, description="Veces que se vende esa mercancía")
    ] = 1,
) -> EscenarioFinanciacion:
    return servicio.escenario_financiacion(sesion, monto, interes_mensual_pct, meses, rotaciones)


# --- Qué hacer esta semana --------------------------------------------------------


@router.get("/recomendaciones")
def recomendaciones(sesion: SesionBD) -> list[Recomendacion]:
    return panel.recomendaciones(sesion)


@router.get("/cobro-prioritario")
def cobro_prioritario(sesion: SesionBD) -> list[ClientePorCobrar]:
    return panel.cobrar_hoy(sesion)


@router.get("/clientes-inactivos")
def clientes_inactivos(sesion: SesionBD) -> list[ClientePorRecuperar]:
    return panel.clientes_por_recuperar(sesion)


@router.get("/cambios-de-precio")
def cambios_de_precio(sesion: SesionBD) -> list[CambioDePrecio]:
    return panel.cambios_de_precio(sesion)
