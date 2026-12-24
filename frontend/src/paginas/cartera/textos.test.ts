import { plazo } from "./textos";

describe("textos de cartera", () => {
  const hoy = new Date(2026, 11, 24, 9);
  it("dice cuánto falta o cuánto lleva vencida", () => {
    expect(plazo("2026-12-24", hoy)).toBe("vence hoy");
    expect(plazo("2026-12-25", hoy)).toBe("vence mañana");
    expect(plazo("2026-12-31", hoy)).toBe("vence en 7 días");
    expect(plazo("2026-12-23", hoy)).toBe("venció ayer");
    expect(plazo("2026-11-14", hoy)).toBe("vencida hace 40 días");
  });
});
