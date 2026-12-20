/** Formatos de cifras en pesos colombianos y porcentajes, como los muestra el tablero. */

const MILES = new Intl.NumberFormat("es-CO", { maximumFractionDigits: 0 });
const DECIMAL = new Intl.NumberFormat("es-CO", {
  minimumFractionDigits: 0,
  maximumFractionDigits: 2,
});

/** La API manda los decimales como texto para no perder precisión. */
export function aNumero(valor: string | number | null | undefined): number {
  if (valor === null || valor === undefined || valor === "") return 0;
  const numero = typeof valor === "number" ? valor : Number(valor);
  return Number.isFinite(numero) ? numero : 0;
}

/** «$5.160.000» y «−$340.000» (con el signo menos tipográfico). */
export function pesos(valor: string | number | null | undefined): string {
  const numero = Math.round(aNumero(valor));
  return `${numero < 0 ? "−" : ""}$${MILES.format(Math.abs(numero))}`;
}

/** «$5,16M», «$760k», «$900»: para ejes, mosaicos y espacios cortos. */
export function pesosCortos(valor: string | number | null | undefined): string {
  const numero = aNumero(valor);
  const signo = numero < 0 ? "−" : "";
  const absoluto = Math.abs(numero);
  if (absoluto >= 1_000_000) return `${signo}$${DECIMAL.format(redondear(absoluto / 1e6, 2))}M`;
  if (absoluto >= 1_000) return `${signo}$${MILES.format(Math.round(absoluto / 1e3))}k`;
  return `${signo}$${MILES.format(Math.round(absoluto))}`;
}

/** «38,4%». Sin decimales cuando la cifra es entera. */
export function porcentaje(valor: string | number | null | undefined, decimales = 1): string {
  return `${new Intl.NumberFormat("es-CO", { maximumFractionDigits: decimales }).format(
    redondear(aNumero(valor), decimales),
  )}%`;
}

const MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"];
const MESES_LARGOS = [
  "enero",
  "febrero",
  "marzo",
  "abril",
  "mayo",
  "junio",
  "julio",
  "agosto",
  "septiembre",
  "octubre",
  "noviembre",
  "diciembre",
];

/** «2026-10» → «Oct». */
export function mesCorto(mes: string): string {
  const numero = Number(mes.slice(5, 7));
  return MESES[numero - 1] ?? mes;
}

/** «2026-10-01» → «octubre». Lee la fecha sin zona horaria para no correr el día. */
export function nombreDelMes(fecha: string): string {
  const numero = Number(fecha.slice(5, 7));
  return MESES_LARGOS[numero - 1] ?? "";
}

/** «1 oct – 20 oct 2026», o un solo día si el rango empieza y termina igual. */
export function rangoDeFechas(desde: string, hasta: string): string {
  const dia = (f: string) =>
    `${String(Number(f.slice(8, 10)))} ${MESES[Number(f.slice(5, 7)) - 1]?.toLowerCase() ?? ""}`;
  const anio = hasta.slice(0, 4);
  return desde === hasta ? `${dia(hasta)} ${anio}` : `${dia(desde)} – ${dia(hasta)} ${anio}`;
}

function redondear(valor: number, decimales: number): number {
  const factor = 10 ** decimales;
  return Math.round(valor * factor) / factor;
}
