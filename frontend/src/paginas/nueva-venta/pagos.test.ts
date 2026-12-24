import type { VentaSalida } from "@/api/generado/modelos";

import { partesDelPago } from "./pagos";

const venta = (cambios: Partial<VentaSalida>): VentaSalida =>
  ({
    total: "488500.00",
    saldo_aplicado: "40000.00",
    forma_pago: "CREDITO",
    pagos: [],
    ...cambios,
  }) as VentaSalida;

describe("partes del pago", () => {
  it("separa saldo a favor, abono y lo fiado", () => {
    const r = partesDelPago(
      venta({ pagos: [{ medio_pago: "NEQUI", valor: "100000.00" }] as VentaSalida["pagos"] }),
    );
    expect(r.pagadoHoy).toBe(140000);
    expect(r.fiado).toBe(348500);
    expect(r.partes.map((p) => p.nombre)).toEqual(["Saldo a favor", "Nequi", "A crédito"]);
  });

  it("de contado no queda nada fiado", () => {
    const r = partesDelPago(
      venta({
        forma_pago: "CONTADO",
        saldo_aplicado: "0",
        pagos: [{ medio_pago: "EFECTIVO", valor: "488500.00" }] as VentaSalida["pagos"],
      }),
    );
    expect(r.fiado).toBe(0);
    expect(r.partes).toHaveLength(1);
  });
});
