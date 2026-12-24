import { getDocumentosComprobanteUrl } from "@/api/generado/documentos/documentos";
import { abrirArchivo } from "@/lib/archivos";

/** Abre el comprobante de la venta en una pestaña nueva. */
export function abrirComprobante(ventaId: string): Promise<void> {
  return abrirArchivo(getDocumentosComprobanteUrl(ventaId));
}
