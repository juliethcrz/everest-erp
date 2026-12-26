import { describe, expect, it } from "vitest";

import { contrasenaTemporal, moduloDe, ultimoAcceso } from "./textos";

describe("textos de usuarios", () => {
  it("genera contraseñas temporales de 12 caracteres con símbolo y dígito", () => {
    const clave = contrasenaTemporal();
    expect(clave).toHaveLength(12);
    expect(clave).toMatch(/[#$%*+\-?][2-9]$/);
    expect(clave).not.toMatch(/[0Ol1]/);
    expect(contrasenaTemporal()).not.toBe(clave);
  });

  it("agrupa los permisos por módulo y escribe el último acceso", () => {
    expect(moduloDe("ventas.anular")).toBe("ventas");
    const ahora = new Date("2026-12-26T12:00:00Z");
    expect(ultimoAcceso(null, ahora)).toBe("Nunca");
    expect(ultimoAcceso("2026-12-26T08:00:00Z", ahora)).toBe("Hoy");
    expect(ultimoAcceso("2026-12-23T08:00:00Z", ahora)).toBe("Hace 3 días");
  });
});
