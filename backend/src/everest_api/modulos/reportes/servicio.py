"""Genera los informes, arma el paquete del contador y deja el rastro de cada descarga."""

import io
import zipfile
from dataclasses import dataclass
from urllib.parse import quote

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from everest_api.core.errores import ErrorDeNegocio, NoEncontrado
from everest_api.modulos.adjuntos.servicio import logo_en_bytes
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.compras.modelos import Compra, EstadoCompra
from everest_api.modulos.configuracion.servicio import obtener_empresa
from everest_api.modulos.estadisticas.comun import variacion
from everest_api.modulos.estadisticas.periodo import NOMBRES_MES, mes_ancla
from everest_api.modulos.finanzas import resultado
from everest_api.modulos.finanzas.resultado import CERO, Periodo, porcentaje
from everest_api.modulos.reportes.catalogo import INFORMES, Contexto, Formato
from everest_api.modulos.reportes.esquemas import (
    InformeDisponible,
    ReporteGeneradoSalida,
    ResumenDelMes,
)
from everest_api.modulos.reportes.modelos import ReporteGenerado
from everest_api.modulos.reportes.render import a_excel, a_pdf
from everest_api.modulos.tablero.servicio import hoy

TIPOS = {
    Formato.PDF: ("application/pdf", "pdf"),
    Formato.EXCEL: ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"),
}


@dataclass(frozen=True)
class Archivo:
    contenido: bytes
    nombre: str
    tipo: str

    @property
    def disposicion(self) -> str:
        """Nombre con tildes para los navegadores modernos y uno ASCII de respaldo (RFC 6266)."""
        respaldo = self.nombre.encode("ascii", "ignore").decode() or "informe"
        return f"attachment; filename=\"{respaldo}\"; filename*=UTF-8''{quote(self.nombre)}"


def contexto(mes: str | None) -> Contexto:
    inicio = mes_ancla(mes)
    completo = Periodo.mes(inicio.year, inicio.month)
    en_curso = completo.desde <= hoy() <= completo.hasta
    return Contexto(
        periodo=Periodo(completo.desde, min(completo.hasta, hoy())),
        etiqueta=f"{NOMBRES_MES[inicio.month - 1].capitalize()} de {inicio.year}"
        + (" (en curso)" if en_curso else ""),
        mes=inicio.strftime("%Y-%m"),
        en_curso=en_curso,
    )


def disponibles() -> list[InformeDisponible]:
    return [
        InformeDisponible(
            codigo=d.codigo,
            nombre=d.nombre,
            descripcion=d.descripcion,
            formatos=[Formato.PDF, Formato.EXCEL],
            formato_del_paquete=d.formato_del_paquete,
            en_el_paquete=d.en_el_paquete,
        )
        for d in INFORMES.values()
    ]


def _construir(sesion: Session, codigo: str, c: Contexto, formato: Formato) -> Archivo:
    definicion = INFORMES.get(codigo)
    if definicion is None:
        raise NoEncontrado("Ese informe no existe")
    informe = definicion.construir(sesion, c)
    empresa = obtener_empresa(sesion)
    contenido = (
        a_pdf(informe, empresa, logo_en_bytes(sesion))
        if formato == Formato.PDF
        else a_excel(informe, empresa)
    )
    tipo, extension = TIPOS[formato]
    return Archivo(contenido, f"{informe.codigo} {definicion.nombre}.{extension}", tipo)


def _registrar(
    sesion: Session,
    informe: str,
    c: Contexto,
    formato: str,
    actor: UsuarioActual,
    archivos: int = 1,
    detalle: str | None = None,
) -> None:
    sesion.add(
        ReporteGenerado(
            informe=informe,
            periodo=c.mes,
            formato=formato,
            archivos=archivos,
            detalle=detalle,
            generado_por=actor.id,
            generado_por_correo=actor.correo,
        )
    )
    sesion.commit()


def generar(
    sesion: Session, codigo: str, mes: str | None, formato: Formato, actor: UsuarioActual
) -> Archivo:
    c = contexto(mes)
    archivo = _construir(sesion, codigo, c, formato)
    _registrar(sesion, codigo, c, formato.value, actor)
    return archivo


def paquete(sesion: Session, mes: str | None, codigos: list[str], actor: UsuarioActual) -> Archivo:
    """El paquete del contador: cada informe en su formato, en un solo ZIP."""
    if len(set(codigos)) != len(codigos):
        raise ErrorDeNegocio("Hay informes repetidos en el paquete")
    c = contexto(mes)
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as zip_:
        for codigo in codigos:
            definicion = INFORMES.get(codigo)
            if definicion is None:
                raise NoEncontrado(f"El informe {codigo} no existe")
            archivo = _construir(sesion, codigo, c, definicion.formato_del_paquete)
            zip_.writestr(archivo.nombre, archivo.contenido)
    _registrar(sesion, "paquete", c, "ZIP", actor, len(codigos), ", ".join(codigos))
    return Archivo(salida.getvalue(), f"Paquete contable {c.mes}.zip", "application/zip")


def historial(sesion: Session, limite: int) -> list[ReporteGeneradoSalida]:
    filas = sesion.scalars(
        select(ReporteGenerado).order_by(ReporteGenerado.generado_en.desc()).limit(limite)
    )
    return [ReporteGeneradoSalida.model_validate(f) for f in filas]


def resumen_del_mes(sesion: Session, mes: str | None) -> ResumenDelMes:
    c = contexto(mes)
    datos = resultado.resultado_ventas(sesion, c.periodo)
    anterior = resultado.resultado_ventas(sesion, c.periodo.mes_anterior())
    flete = sesion.scalar(
        select(func.coalesce(func.sum(Compra.transporte), 0)).where(
            Compra.estado == EstadoCompra.REGISTRADA,
            Compra.fecha >= c.periodo.inicio,
            Compra.fecha < c.periodo.fin,
        )
    )
    caja = resultado.flujo_de_caja(sesion, c.periodo)
    return ResumenDelMes(
        mes=c.mes,
        etiqueta=c.etiqueta,
        vendido=datos.ventas,
        numero_ventas=datos.numero_ventas,
        clientes=datos.clientes,
        contra_mes_anterior_pct=variacion(datos.ventas, anterior.ventas),
        costo_de_mercancia=datos.costo,
        costo_sobre_ventas_pct=porcentaje(datos.costo, datos.ventas - datos.iva),
        flete_del_mes=flete or CERO,
        ganancia_bruta=datos.ganancia_bruta,
        margen_bruto_pct=datos.margen_bruto_pct,
        despues_de_gastos=datos.ganancia_bruta - resultado.gastos(sesion, c.periodo),
        entro_a_caja=caja.neto,
        vendido_a_credito=datos.credito_pendiente,
    )
