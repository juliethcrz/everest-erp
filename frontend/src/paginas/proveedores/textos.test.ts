import { describe, expect, it } from "vitest";

import { lugar } from "./textos";

describe("textos de proveedores", () => {
  it("no repite el departamento cuando coincide con el municipio", () => {
    const base = { municipio_codigo: "x", departamento_codigo: "y" };
    expect(lugar({ ...base, municipio: "Bogotá, D.C.", departamento: "Bogotá, D.C." })).toBe(
      "Bogotá, D.C.",
    );
    expect(lugar({ ...base, municipio: "Tunja", departamento: "Boyacá" })).toBe("Tunja, Boyacá");
  });
});
