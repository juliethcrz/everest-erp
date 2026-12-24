import { nombreDelSegmento, ultimaVez } from "./segmentos";

describe("segmentos de clientes", () => {
  it("nombra cada segmento", () => {
    expect(nombreDelSegmento("EN_RIESGO")).toBe("En riesgo");
  });

  it("dice cuándo compró por última vez", () => {
    const hoy = new Date("2026-12-24T12:00:00-05:00");
    expect(ultimaVez(null, hoy)).toBe("Nunca ha comprado");
    expect(ultimaVez("2026-12-24", hoy)).toBe("Compró hoy");
    expect(ultimaVez("2026-12-14", hoy)).toBe("Hace 10 días");
    expect(ultimaVez("2026-09-20", hoy)).toBe("Hace 3 meses");
    expect(ultimaVez("2025-06-01", hoy)).toBe("Hace más de un año");
  });
});
