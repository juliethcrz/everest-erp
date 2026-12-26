"""Genera los informes, arma el paquete del contador y deja el rastro de cada descarga."""

import io
import zipfile
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from html import escape
from urllib.parse import quote

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from everest_api.core import correo
from everest_api.core.errores import ErrorDeNegocio, NoEncontrado, ServicioExterno
from everest_api.modulos.adjuntos.servicio import logo_en_bytes
from everest_api.modulos.auth.esquemas import UsuarioActual
from everest_api.modulos.compras.modelos import Compra, EstadoCompra
from everest_api.modulos.configuracion.servicio import obtener_empresa
from everest_api.modulos.estadisticas.comun import variacion
from everest_api.modulos.estadisticas.periodo import NOMBRES_MES, mes_ancla, sumar_meses
from everest_api.modulos.finanzas import resultado
from everest_api.modulos.finanzas.resultado import CERO, Periodo, porcentaje
from everest_api.modulos.reportes.catalogo import GRUPOS, INFORMES, Contexto, Formato
from everest_api.modulos.reportes.esquemas import (
    ColumnaVista,
    EnvioPaquete,
    GrupoInforme,
    HojaVista,
    InformeDisponible,
    LineaResumen,
    MesResumido,
    ReporteGeneradoSalida,
    ResumenDelMes,
    VistaPrevia,
)
from everest_api.modulos.reportes.informe import Valor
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
            grupo=GrupoInforme(GRUPOS[d.codigo]),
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
    enviado_a: str | None = None,
) -> ReporteGenerado:
    fila = ReporteGenerado(
        informe=informe,
        periodo=c.mes,
        formato=formato,
        archivos=archivos,
        detalle=detalle,
        generado_por=actor.id,
        generado_por_correo=actor.correo,
        enviado_a=enviado_a,
    )
    sesion.add(fila)
    sesion.commit()
    return fila


def generar(
    sesion: Session, codigo: str, mes: str | None, formato: Formato, actor: UsuarioActual
) -> Archivo:
    c = contexto(mes)
    archivo = _construir(sesion, codigo, c, formato)
    _registrar(sesion, codigo, c, formato.value, actor)
    return archivo


def _zip(sesion: Session, c: Contexto, codigos: list[str]) -> Archivo:
    if len(set(codigos)) != len(codigos):
        raise ErrorDeNegocio("Hay informes repetidos en el paquete")
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as zip_:
        for codigo in codigos:
            definicion = INFORMES.get(codigo)
            if definicion is None:
                raise NoEncontrado(f"El informe {codigo} no existe")
            archivo = _construir(sesion, codigo, c, definicion.formato_del_paquete)
            zip_.writestr(archivo.nombre, archivo.contenido)
    return Archivo(salida.getvalue(), f"Paquete contable {c.mes}.zip", "application/zip")


def paquete(sesion: Session, mes: str | None, codigos: list[str], actor: UsuarioActual) -> Archivo:
    """El paquete del contador: cada informe en su formato, en un solo ZIP."""
    c = contexto(mes)
    archivo = _zip(sesion, c, codigos)
    _registrar(sesion, "paquete", c, "ZIP", actor, len(codigos), ", ".join(codigos))
    return archivo


# Brevo acepta mensajes de hasta 10 MB con los adjuntos ya codificados en base64 (+33 %)
TOPE_ADJUNTO = 7 * 1024 * 1024


def enviar_paquete(
    sesion: Session, datos: EnvioPaquete, actor: UsuarioActual
) -> ReporteGeneradoSalida:
    """Envía el paquete por correo. Solo queda en el historial si el correo salió."""
    c = contexto(datos.mes)
    archivo = _zip(sesion, c, datos.informes)
    if len(archivo.contenido) > TOPE_ADJUNTO:
        raise ErrorDeNegocio(
            "El paquete supera el tamaño permitido para un correo. Descárguelo y compártalo "
            "por otro medio."
        )
    empresa = obtener_empresa(sesion)
    nombres = [INFORMES[codigo].nombre for codigo in datos.informes]
    asunto = f"Paquete contable de {c.etiqueta.lower()} · {empresa.nombre}"
    nota = datos.mensaje.strip() if datos.mensaje else None
    texto = "\n".join(
        [
            "Cordial saludo:",
            "",
            f"Se adjunta el paquete contable de {c.etiqueta.lower()} de {empresa.nombre}.",
            *([nota, ""] if nota else [""]),
            "Contenido:",
            *(f"- {n}" for n in nombres),
            "",
            f"Enviado desde Everest ERP por {actor.correo}.",
            "La información es confidencial y está dirigida solo a su destinatario.",
        ]
    )
    html = (
        "<p>Cordial saludo:</p>"
        f"<p>Se adjunta el paquete contable de {escape(c.etiqueta.lower())} de "
        f"<strong>{escape(empresa.nombre)}</strong>.</p>"
        + (f"<p>{escape(nota)}</p>" if nota else "")
        + "<p>Contenido:</p><ul>"
        + "".join(f"<li>{escape(n)}</li>" for n in nombres)
        + "</ul>"
        f'<p style="color:#6b6e76;font-size:12px">Enviado desde Everest ERP por '
        f"{escape(actor.correo)}. La información es confidencial y está dirigida solo a su "
        "destinatario.</p>"
    )
    enviado = correo.enviar(
        correo.Correo(
            para=datos.para,
            asunto=asunto,
            texto=texto,
            html=html,
            adjuntos=(correo.Adjunto(archivo.nombre, archivo.contenido, archivo.tipo),),
        )
    )
    if not enviado:
        raise ServicioExterno("No fue posible enviar el correo. Intente de nuevo más tarde.")
    fila = _registrar(
        sesion,
        "paquete",
        c,
        "ZIP",
        actor,
        len(datos.informes),
        ", ".join(datos.informes),
        enviado_a=datos.para,
    )
    return ReporteGeneradoSalida.model_validate(fila)


# --- Vista previa -----------------------------------------------------------------

FILAS_DE_VISTA = 100


def _texto(valor: Valor) -> str | None:
    if valor is None:
        return None
    if isinstance(valor, datetime | date):
        return valor.isoformat()
    return str(valor)


def vista_previa(sesion: Session, codigo: str, mes: str | None) -> VistaPrevia:
    """El informe como datos, para verlo en pantalla antes de descargarlo. No deja rastro."""
    definicion = INFORMES.get(codigo)
    if definicion is None:
        raise NoEncontrado("Ese informe no existe")
    informe = definicion.construir(sesion, contexto(mes))
    hojas = []
    for hoja in informe.hojas:
        sumables = [c.sumar for c in hoja.columnas]
        totales = None
        if any(sumables):
            totales = [
                _texto(
                    sum(
                        (Decimal(str(f[i])) for f in hoja.filas if f[i] is not None),
                        Decimal(0),
                    )
                )
                if sumar
                else None
                for i, sumar in enumerate(sumables)
            ]
        hojas.append(
            HojaVista(
                titulo=hoja.titulo,
                columnas=[
                    ColumnaVista(nombre=c.nombre, tipo=c.tipo, sumar=c.sumar) for c in hoja.columnas
                ],
                filas=[[_texto(v) for v in f] for f in hoja.filas[:FILAS_DE_VISTA]],
                total_filas=len(hoja.filas),
                totales=totales,
            )
        )
    return VistaPrevia(
        codigo=informe.codigo,
        titulo=informe.titulo,
        periodo=informe.periodo,
        resumen=[
            LineaResumen(concepto=t, valor=_texto(v), tipo=tipo) for t, v, tipo in informe.resumen
        ],
        hojas=hojas,
        nota=informe.nota,
    )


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
    gastos = resultado.gastos(sesion, c.periodo)
    ultimos = []
    for k in range(5, -1, -1):
        inicio = sumar_meses(c.periodo.desde, -k)
        periodo = Periodo.mes(inicio.year, inicio.month)
        periodo = Periodo(periodo.desde, min(periodo.hasta, hoy()))
        r = resultado.resultado_ventas(sesion, periodo)
        ultimos.append(
            MesResumido(
                mes=inicio.strftime("%Y-%m"),
                ventas=r.ventas,
                utilidad_operacional=r.ganancia_bruta - resultado.gastos(sesion, periodo),
            )
        )
    return ResumenDelMes(
        mes=c.mes,
        etiqueta=c.etiqueta,
        en_curso=c.en_curso,
        ventas=datos.ventas,
        numero_ventas=datos.numero_ventas,
        clientes=datos.clientes,
        variacion_mes_anterior_pct=variacion(datos.ventas, anterior.ventas),
        costo_de_ventas=datos.costo,
        costo_sobre_ventas_pct=porcentaje(datos.costo, datos.ventas - datos.iva),
        flete_del_mes=flete or CERO,
        utilidad_bruta=datos.ganancia_bruta,
        margen_bruto_pct=datos.margen_bruto_pct,
        gastos=gastos,
        utilidad_operacional=datos.ganancia_bruta - gastos,
        flujo_neto_de_caja=caja.neto,
        ventas_a_credito_pendientes=datos.credito_pendiente,
        ultimos_meses=ultimos,
    )
