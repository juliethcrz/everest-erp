import type { VentaSalida } from "@/api/generado/modelos";
import { aNumero } from "@/lib/formato";

import { nombreDelMedio } from "../ventas/textos";

const COLORES = { saldo: "#2fa36b", credito: "#e0a23a", medios: ["#2563d9", "#13254a", "#6b4fd8"] };

/** Partes del total en el orden en que se pagó, para la barra y su leyenda. */
export function partesDelPago(venta: VentaSalida) {
  const saldo = aNumero(venta.saldo_aplicado);
  const pagado = venta.pagos.reduce((s, p) => s + aNumero(p.valor), 0);
  const fiado =
    venta.forma_pago === "CREDITO" ? Math.max(0, aNumero(venta.total) - saldo - pagado) : 0;
  return {
    pagadoHoy: saldo + pagado,
    fiado,
    partes: [
      ...(saldo > 0 ? [{ nombre: "Saldo a favor", valor: saldo, color: COLORES.saldo }] : []),
      ...venta.pagos.map((p, i) => ({
        nombre: nombreDelMedio(p.medio_pago),
        valor: aNumero(p.valor),
        color: COLORES.medios[i % 3] ?? "#2563d9",
      })),
      ...(fiado > 0 ? [{ nombre: "A crédito", valor: fiado, color: COLORES.credito }] : []),
    ],
  };
}
