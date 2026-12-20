import { diaCorto, mesDe, nombreDelMedio, rangoDelMes } from "./textos";

describe("textos de ventas", () => {
  it("convierte un mes en su primer y último día", () => {
    expect(rangoDelMes("2026-10")).toEqual({ desde: "2026-10-01", hasta: "2026-10-31" });
    expect(rangoDelMes("2028-02")).toEqual({ desde: "2028-02-01", hasta: "2028-02-29" });
  });

  it("sin mes válido usa el de hoy", () => {
    const hoy = new Date(2026, 11, 20);
    expect(mesDe(hoy)).toBe("2026-12");
    expect(rangoDelMes("", hoy).desde).toBe("2026-12-01");
  });

  it("nombra medios y fechas", () => {
    expect(nombreDelMedio("NEQUI")).toBe("Nequi");
    expect(nombreDelMedio("CREDITO")).toBe("Crédito");
    expect(diaCorto("2026-10-20T15:04:00-05:00")).toBe("20/10");
  });
});
