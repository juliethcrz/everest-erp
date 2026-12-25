/** Error que devuelve la API, con un mensaje listo para mostrar a la usuaria. */
export class ErrorApi extends Error {
  readonly estado: number;

  constructor(estado: number, mensaje: string) {
    super(mensaje);
    this.name = "ErrorApi";
    this.estado = estado;
  }
}

interface DetalleDeValidacion {
  loc?: (string | number)[];
  msg?: string;
}

/** Convierte el `detail` de FastAPI (texto o lista de validaciones) en una frase. */
export function mensajeDeError(cuerpo: unknown, estado: number): string {
  const detalle = (cuerpo as { detail?: unknown } | null)?.detail;
  if (typeof detalle === "string") return detalle;
  if (Array.isArray(detalle) && detalle.length > 0) {
    const primero = detalle[0] as DetalleDeValidacion;
    // Pydantic antepone «Value error, » a los mensajes propios del backend
    const texto = (primero.msg ?? "").replace(/^Value error, /, "");
    if (texto) return texto;
  }
  if (estado === 413) return "El archivo o los datos son demasiado grandes.";
  if (estado === 429) return "Demasiados intentos. Intente de nuevo en unos minutos.";
  if (estado >= 500) return "Error del servidor. Intente de nuevo en unos momentos.";
  return "No fue posible completar la operación.";
}
