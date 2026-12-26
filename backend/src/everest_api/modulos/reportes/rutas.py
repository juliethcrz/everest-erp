"""Reportes del mes (pantalla 12). Cada descarga queda registrada en el historial."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from everest_api.modulos.auth.dependencias import SesionBD, requiere_permiso
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.reportes import servicio
from everest_api.modulos.reportes.catalogo import Formato
from everest_api.modulos.reportes.esquemas import (
    EnvioPaquete,
    InformeDisponible,
    PaquetePedido,
    ReporteGeneradoSalida,
    ResumenDelMes,
    VistaPrevia,
)

router = APIRouter(
    prefix="/api/reportes",
    tags=["reportes"],
    # Los informes traen costos, márgenes y cartera
    dependencies=[Depends(requiere_permiso("costos.ver"))],
)

PuedeGenerar = Annotated[UsuarioActual, Depends(requiere_permiso("reportes.generar"))]
Mes = Annotated[str | None, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]


def _descarga(archivo: servicio.Archivo) -> Response:
    return Response(
        archivo.contenido,
        media_type=archivo.tipo,
        headers={"Content-Disposition": archivo.disposicion, "Cache-Control": "private, no-store"},
    )


@router.get("")
def disponibles(_: PuedeGenerar) -> list[InformeDisponible]:
    return servicio.disponibles()


@router.get("/resumen")
def resumen(sesion: SesionBD, _: PuedeGenerar, mes: Mes = None) -> ResumenDelMes:
    return servicio.resumen_del_mes(sesion, mes)


@router.get("/historial")
def historial(
    sesion: SesionBD, _: PuedeGenerar, limite: Annotated[int, Query(ge=1, le=100)] = 7
) -> list[ReporteGeneradoSalida]:
    return servicio.historial(sesion, limite)


@router.post("/paquete", response_class=Response)
def paquete(datos: PaquetePedido, sesion: SesionBD, actor: PuedeGenerar) -> Response:
    return _descarga(servicio.paquete(sesion, datos.mes, datos.informes, actor))


@router.post("/paquete/enviar")
def enviar_paquete(
    datos: EnvioPaquete, sesion: SesionBD, actor: PuedeGenerar
) -> ReporteGeneradoSalida:
    """Envía el paquete por correo con el ZIP adjunto; queda en el historial con su destino."""
    return servicio.enviar_paquete(sesion, datos, actor)


@router.get("/{codigo}/vista")
def vista_previa(codigo: str, sesion: SesionBD, _: PuedeGenerar, mes: Mes = None) -> VistaPrevia:
    return servicio.vista_previa(sesion, codigo, mes)


@router.get("/{codigo}", response_class=Response)
def generar(
    codigo: str,
    sesion: SesionBD,
    actor: PuedeGenerar,
    mes: Mes = None,
    formato: Formato = Formato.PDF,
) -> Response:
    return _descarga(servicio.generar(sesion, codigo, mes, formato, actor))
