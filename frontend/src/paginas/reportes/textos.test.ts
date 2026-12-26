import { describe, expect, it } from "vitest";

import { PATRON_CORREO, alaDerecha, celda, periodoLargo } from "./textos";

describe("textos de reportes", () => {
  it("escribe cada celda según su tipo", () => {
    expect(celda("295000.00", "PESOS")).toBe("$295.000");
    expect(celda("49.2", "PORCENTAJE")).toBe("49,2%");
    expect(celda("1200", "ENTERO")).toBe("1.200");
    expect(celda(null, "TEXTO")).toBe("—");
    expect(celda("Ana Ruiz", "TEXTO")).toBe("Ana Ruiz");
  });

  it("alinea las cifras a la derecha", () => {
    expect(alaDerecha("PESOS")).toBe(true);
    expect(alaDerecha("TEXTO")).toBe(false);
  });

  it("valida el correo y nombra el período", () => {
    expect(PATRON_CORREO.test("contadora@estudio.co")).toBe(true);
    expect(PATRON_CORREO.test("contadora")).toBe(false);
    expect(periodoLargo("2026-11")).toBe("noviembre de 2026");
    expect(periodoLargo("2026-11", true)).toBe("Noviembre de 2026");
  });
});
