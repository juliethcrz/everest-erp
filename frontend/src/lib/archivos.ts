import { pedir } from "@/api/cliente";

/**
 * Abre en una pestaña nueva un PDF que exige la sesión (comprobantes, recibos). La pestaña
 * se abre antes de esperar la descarga: abierta después, el navegador la bloquea.
 */
export async function abrirArchivo(ruta: string): Promise<void> {
  const pestana = window.open("", "_blank");
  // pedir devuelve el archivo tal cual cuando la respuesta no es JSON
  const archivo = await pedir<Blob>(ruta, { method: "GET" });
  const url = URL.createObjectURL(archivo);
  if (pestana) pestana.location.href = url;
  else window.location.href = url;
  setTimeout(() => {
    URL.revokeObjectURL(url);
  }, 60_000);
}
