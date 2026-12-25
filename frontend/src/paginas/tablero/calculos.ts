import type { DeudorSalida } from "@/api/generado/modelos";
import { SegmentoRFM } from "@/api/generado/modelos";
import { pesos } from "@/lib/formato";

/** Cálculos puros del tablero, aparte de los componentes para poder probarlos. */

/** Suma corrida: [1, 2, 3] → [1, 3, 6]. */
export function acumular(valores: number[]): number[] {
  return valores.reduce<number[]>((serie, v) => [...serie, (serie.at(-1) ?? 0) + v], []);
}

/** Punto final del arco del medidor (semicírculo de radio 90 centrado en 110,110). */
export function finDelArco(avance: number): { x: number; y: number } {
  const angulo = (Math.min(100, Math.max(0, avance)) / 100) * Math.PI;
  return { x: 110 - 90 * Math.cos(angulo), y: 110 - 90 * Math.sin(angulo) };
}

/** Enlace de WhatsApp con el recordatorio ya escrito. Colombia: indicativo 57. */
export function enlaceWhatsApp(
  deudor: Pick<DeudorSalida, "celular" | "nombre" | "deuda">,
): string | null {
  const digitos = deudor.celular?.replace(/\D/g, "") ?? "";
  if (digitos.length < 10) return null;
  const numero = digitos.length === 10 ? `57${digitos}` : digitos;
  const nombre = deudor.nombre.split(" ")[0] ?? deudor.nombre;
  const texto = `Hola ${nombre}, te escribo de Everest para recordarte tu saldo de ${pesos(deudor.deuda)}. ¡Gracias!`;
  return `https://wa.me/${numero}?text=${encodeURIComponent(texto)}`;
}

/** Cómo se llama y qué significa cada segmento de recencia, frecuencia y valor. */
export const SEGMENTOS: { clave: SegmentoRFM; nombre: string; detalle: string }[] = [
  { clave: SegmentoRFM.CAMPEONES, nombre: "Campeones", detalle: "compra frecuente y reciente" },
  { clave: SegmentoRFM.LEALES, nombre: "Leales", detalle: "compra recurrente" },
  {
    clave: SegmentoRFM.POTENCIALES,
    nombre: "Potenciales",
    detalle: "compra reciente, baja frecuencia",
  },
  { clave: SegmentoRFM.EN_RIESGO, nombre: "En riesgo", detalle: "sin compras recientes" },
  { clave: SegmentoRFM.PERDIDOS, nombre: "Perdidos", detalle: "inactivos por período prolongado" },
  {
    clave: SegmentoRFM.SIN_COMPRAS,
    nombre: "Sin compras",
    detalle: "registrados sin compras",
  },
];
