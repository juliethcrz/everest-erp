import { describe, expect, it } from "vitest";

import { IMPULSOR, contable, mesYAnio, mesesDeCobertura } from "./textos";

describe("textos de proyecciones", () => {
  it("escribe cada impulsor con su unidad", () => {
    expect(IMPULSOR.CLIENTES.formato("12.40")).toBe("12,4");
    expect(IMPULSOR.TICKET.formato("124615")).toBe("$124.615");
    expect(IMPULSOR.MARGEN.formato("41.2")).toBe("41,2 %");
    expect(IMPULSOR.TENDENCIA.formato("1.5")).toBe("+1,5 %");
    expect(IMPULSOR.TENDENCIA.formato("-0.25")).toBe("−0,25 %");
  });

  it("presenta las cifras como un estado financiero", () => {
    expect(contable(-340000)).toBe("($340.000)");
    expect(contable(340000, true)).toBe("($340.000)");
    expect(contable(0, true)).toBe("$0");
    expect(contable("1500000")).toBe("$1.500.000");
  });

  it("calcula los meses de cobertura de caja", () => {
    expect(mesesDeCobertura(4_500_000, 2_000_000)).toBe(2.3);
    expect(mesesDeCobertura(1, 0)).toBeNull();
    expect(mesYAnio("2026-12")).toBe("Dic 2026");
  });
});
