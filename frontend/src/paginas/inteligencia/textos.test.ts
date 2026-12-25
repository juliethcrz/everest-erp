import { describe, expect, it } from "vitest";

import { probabilidad, SIMULADORES } from "./textos";

describe("textos de inteligencia", () => {
  it("hay ocho simuladores con clave única", () => {
    expect(new Set(SIMULADORES.map((s) => s.clave)).size).toBe(8);
  });
  it("la probabilidad de pago se muestra en porcentaje entero", () => {
    expect(probabilidad("0.836")).toBe(84);
    expect(probabilidad(1)).toBe(100);
  });
});
