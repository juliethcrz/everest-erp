"""Comprobantes en PDF y mensajes de WhatsApp (RF-098, RF-100 y RF-101).

El comprobante de venta no es la factura electrónica de la DIAN: esa llega en la versión 2
(ADR 010) y así lo dice el pie del documento.
"""

import uuid
from decimal import Decimal
from urllib.parse import quote

from sqlalchemy import select
from sqlalchemy.orm import Session

from everest_api.core.errores import ErrorDeNegocio, NoEncontrado
from everest_api.core.seguridad import crear_enlace_documento
from everest_api.modulos.adjuntos.servicio import logo_en_bytes
from everest_api.modulos.cartera import servicio as cartera
from everest_api.modulos.cartera.modelos import CuentaPorCobrar, ReciboPago
from everest_api.modulos.configuracion.servicio import obtener_empresa
from everest_api.modulos.documentos.esquemas import MensajeWhatsApp
from everest_api.modulos.documentos.pdf import DocumentoPDF, fecha_hora, pesos
from everest_api.modulos.terceros.modelos import Tercero
from everest_api.modulos.ventas.modelos import FormaPago, Venta
from everest_api.modulos.ventas.servicio import obtener_venta

VENTA = "venta"
RECIBO = "recibo"
MEDIOS = {
    "EFECTIVO": "efectivo",
    "NEQUI": "Nequi",
    "DAVIPLATA": "Daviplata",
    "TRANSFERENCIA": "transferencia",
    "TARJETA": "tarjeta",
}


def _cliente(sesion: Session, cliente_id: uuid.UUID) -> Tercero:
    cliente = sesion.get(Tercero, cliente_id)
    if cliente is None:
        raise NoEncontrado("El cliente no existe")
    return cliente


def _lugar(cliente: Tercero) -> str:
    if cliente.municipio is None:
        return ""
    return f"{cliente.municipio.nombre}, {cliente.municipio.departamento.nombre}"


# --- PDF -----------------------------------------------------------------------------


def comprobante_venta(sesion: Session, venta_id: uuid.UUID) -> tuple[bytes, str]:
    venta = obtener_venta(sesion, venta_id)
    cliente = _cliente(sesion, venta.cliente_id)
    pdf = DocumentoPDF(
        obtener_empresa(sesion), "Comprobante de venta", venta.numero, logo=logo_en_bytes(sesion)
    )

    documento = (
        f"{venta.cliente_tipo_documento.value} {venta.cliente_numero_documento}"
        if venta.cliente_numero_documento
        else "Sin documento"
    )
    pdf.etiqueta_valor("Cliente", venta.cliente_nombre, 70)
    pdf.etiqueta_valor("Documento", documento, 40)
    pdf.etiqueta_valor("Celular", cliente.celular or "", 30)
    pdf.etiqueta_valor("Fecha", fecha_hora(venta.fecha), 40)
    pdf.ln(12)
    if lugar := _lugar(cliente):
        pdf.etiqueta_valor("Ubicación", lugar, 70)
        pdf.ln(12)

    pdf.tabla(
        ["Producto", "Cant.", "Precio", "Descuento", "Total"],
        [
            [
                f"{item.descripcion} ({item.sku})"[:60],
                str(item.cantidad),
                pesos(item.precio_unitario),
                pesos(item.descuento) if item.descuento else "—",
                pesos(item.total),
            ]
            for item in venta.items
        ],
        [92, 14, 26, 26, 26],
        derecha={1, 2, 3, 4},
    )

    lineas = [("Subtotal", pesos(venta.subtotal), False)]
    if venta.descuento:
        lineas.append(("Descuento", f"−{pesos(venta.descuento)}", False))
    if venta.iva:
        lineas.append(("IVA incluido", pesos(venta.iva), False))
    lineas.append(("Total", pesos(venta.total), True))
    if venta.saldo_aplicado:
        lineas.append(("Pagado con saldo a favor", pesos(venta.saldo_aplicado), False))
    for pago in venta.pagos:
        lineas.append((f"Pagado en {MEDIOS[pago.medio_pago]}", pesos(pago.valor), False))
    cuenta = sesion.scalars(
        select(CuentaPorCobrar).where(CuentaPorCobrar.venta_id == venta.id)
    ).one_or_none()
    if cuenta:
        lineas.append(("Saldo pendiente", pesos(cuenta.saldo), True))
    pdf.totales(lineas)

    if cuenta:
        pdf.nota(f"Venta a crédito. Fecha límite de pago: {cuenta.fecha_vencimiento:%d/%m/%Y}.")
    if venta.estado.value == "ANULADA":
        pdf.nota(f"VENTA ANULADA. Motivo: {venta.motivo_anulacion}")
    pdf.nota(
        "Gracias por su compra. Este comprobante no reemplaza la factura electrónica de venta."
    )
    return pdf.bytes(), f"{venta.numero}.pdf"


def recibo_de_abono(sesion: Session, recibo_id: uuid.UUID) -> tuple[bytes, str]:
    recibo = sesion.get(ReciboPago, recibo_id)
    if recibo is None:
        raise NoEncontrado("El recibo no existe")
    detalle = cartera.obtener_recibo(sesion, recibo_id)
    cliente = _cliente(sesion, recibo.cliente_id)
    pdf = DocumentoPDF(
        obtener_empresa(sesion), "Recibo de abono", recibo.numero, logo=logo_en_bytes(sesion)
    )

    pdf.etiqueta_valor("Recibimos de", cliente.nombre, 80)
    pdf.etiqueta_valor("Medio de pago", MEDIOS[recibo.medio_pago], 40)
    pdf.etiqueta_valor("Fecha", fecha_hora(recibo.fecha), 50)
    pdf.ln(14)
    pdf.tabla(
        ["Abonado a la compra", "Valor abonado", "Saldo pendiente de la compra"],
        [[a.venta_numero, pesos(a.valor), pesos(a.saldo_restante)] for a in detalle.aplicado_a],
        [84, 50, 50],
        derecha={1, 2},
    )
    pdf.totales(
        [
            ("Total recibido", pesos(recibo.valor), True),
            ("Saldo pendiente total", pesos(detalle.deuda_restante), False),
        ]
    )
    if recibo.referencia:
        pdf.nota(f"Referencia de la transacción: {recibo.referencia}")
    if recibo.eliminado_en:
        pdf.nota(f"RECIBO ANULADO. Motivo: {recibo.motivo_eliminacion}")
    return pdf.bytes(), f"{recibo.numero}.pdf"


def por_enlace(sesion: Session, tipo: str, documento_id: uuid.UUID) -> tuple[bytes, str]:
    if tipo == VENTA:
        return comprobante_venta(sesion, documento_id)
    if tipo == RECIBO:
        return recibo_de_abono(sesion, documento_id)
    raise NoEncontrado("Documento no encontrado")


# --- WhatsApp ------------------------------------------------------------------------


def _whatsapp(
    cliente: Tercero, mensaje: str, enlace: str | None, archivo: str | None
) -> MensajeWhatsApp:
    if not cliente.celular:
        raise ErrorDeNegocio(f"{cliente.nombre} no tiene celular registrado")
    numero = f"57{cliente.celular}"
    return MensajeWhatsApp(
        celular=numero,
        mensaje=mensaje,
        url_whatsapp=f"https://wa.me/{numero}?text={quote(mensaje)}",
        enlace_pdf=enlace,
        nombre_archivo=archivo,
        autoriza_tratamiento_datos=cliente.autoriza_tratamiento_datos,
    )


def _primer_nombre(cliente: Tercero) -> str:
    return cliente.nombre.split()[0].title()


def whatsapp_venta(sesion: Session, venta_id: uuid.UUID, base_url: str) -> MensajeWhatsApp:
    venta: Venta = obtener_venta(sesion, venta_id)
    cliente = _cliente(sesion, venta.cliente_id)
    empresa = obtener_empresa(sesion)
    enlace = f"{base_url}/api/documentos/{crear_enlace_documento(VENTA, venta.id)}"
    mensaje = (
        f"Hola {_primer_nombre(cliente)}, gracias por tu compra en {empresa.nombre}. "
        f"Te comparto tu comprobante {venta.numero} por {pesos(venta.total)}."
    )
    if venta.forma_pago == FormaPago.CREDITO:
        cuenta = sesion.scalars(
            select(CuentaPorCobrar).where(CuentaPorCobrar.venta_id == venta.id)
        ).one()
        mensaje += (
            f" Quedó a crédito por {pesos(cuenta.saldo)}, "
            f"con fecha de pago hasta el {cuenta.fecha_vencimiento:%d/%m/%Y}."
        )
    mensaje += f"\n\n{enlace}"
    return _whatsapp(cliente, mensaje, enlace, f"{venta.numero}.pdf")


def whatsapp_recibo(sesion: Session, recibo_id: uuid.UUID, base_url: str) -> MensajeWhatsApp:
    detalle = cartera.obtener_recibo(sesion, recibo_id)
    cliente = _cliente(sesion, detalle.cliente_id)
    enlace = f"{base_url}/api/documentos/{crear_enlace_documento(RECIBO, recibo_id)}"
    mensaje = (
        f"Hola {_primer_nombre(cliente)}, recibimos tu abono de {pesos(detalle.valor)}. "
        + (
            f"Tu saldo pendiente queda en {pesos(detalle.deuda_restante)}."
            if detalle.deuda_restante
            else "Quedaste a paz y salvo. ¡Gracias!"
        )
        + f"\n\n{enlace}"
    )
    return _whatsapp(cliente, mensaje, enlace, f"{detalle.numero}.pdf")


def whatsapp_cobro(sesion: Session, cliente_id: uuid.UUID) -> MensajeWhatsApp:
    """Recordatorio de cobro con el saldo y lo vencido, en un tono cordial."""
    cliente = _cliente(sesion, cliente_id)
    estado = cartera.estado_de_cuenta(sesion, cliente_id)
    if not estado.deuda:
        raise ErrorDeNegocio(f"{cliente.nombre} no tiene saldo pendiente")
    empresa = obtener_empresa(sesion)
    hoy = cartera.hoy().date()
    vencidas = [c for c in estado.cuentas if c.vence < hoy]
    mensaje = (
        f"Hola {_primer_nombre(cliente)}, te saluda {empresa.nombre}. "
        f"Te recordamos que tienes un saldo pendiente de {pesos(estado.deuda)}"
    )
    if vencidas:
        vencido = sum((c.saldo for c in vencidas), Decimal(0))
        mensaje += f", de los cuales {pesos(vencido)} ya están vencidos"
    mensaje += (
        ". Puedes abonar por Nequi, Daviplata o directamente en el local. "
        "Si ya hiciste el pago, por favor envíanos el comprobante. ¡Gracias!"
    )
    return _whatsapp(cliente, mensaje, None, None)


def whatsapp_reactivacion(sesion: Session, cliente_id: uuid.UUID) -> MensajeWhatsApp:
    """Para un cliente que dejó de venir (RF-111): cercano, sin hablar de plata."""
    cliente = _cliente(sesion, cliente_id)
    empresa = obtener_empresa(sesion)
    mensaje = (
        f"Hola {_primer_nombre(cliente)}, te saluda {empresa.nombre}. Hace un tiempo no "
        "sabemos de ti y nos acordamos. Nos llegó mercancía nueva y quería mostrártela "
        "antes que a nadie. ¿Te mando unas fotos?"
    )
    return _whatsapp(cliente, mensaje, None, None)
