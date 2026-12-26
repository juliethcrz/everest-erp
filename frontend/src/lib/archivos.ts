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

/** Descarga un archivo que exige la sesión (Excel, ZIP) con el nombre dado. */
export async function descargarArchivo(
  ruta: string,
  nombre: string,
  opciones: RequestInit = { method: "GET" },
): Promise<void> {
  const archivo = await pedir<Blob>(ruta, opciones);
  const url = URL.createObjectURL(archivo);
  const enlace = document.createElement("a");
  enlace.href = url;
  enlace.download = nombre;
  document.body.append(enlace);
  enlace.click();
  enlace.remove();
  setTimeout(() => {
    URL.revokeObjectURL(url);
  }, 60_000);
}
