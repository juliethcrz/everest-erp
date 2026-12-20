import { getDocumentosComprobanteUrl } from "@/api/generado/documentos/documentos";
import { pedir } from "@/api/cliente";

/** Abre el comprobante en una pestaña nueva. Se pide con la sesión y se muestra como archivo. */
export async function abrirComprobante(ventaId: string): Promise<void> {
  // La pestaña se abre antes de esperar: si se abre después, el navegador la bloquea
  const pestana = window.open("", "_blank");
  // pedir devuelve el archivo tal cual cuando la respuesta no es JSON
  const archivo = await pedir<Blob>(getDocumentosComprobanteUrl(ventaId), { method: "GET" });
  const url = URL.createObjectURL(archivo);
  if (pestana) pestana.location.href = url;
  else window.location.href = url;
  setTimeout(() => {
    URL.revokeObjectURL(url);
  }, 60_000);
}
