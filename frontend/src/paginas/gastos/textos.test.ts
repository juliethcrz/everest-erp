import { describe, expect, it } from "vitest";

import type { GastoFijoSalida } from "@/api/generado/modelos";

import { estadoDelFijo, hoyISO, moverMes, usoDelPresupuesto } from "./textos";

describe("moverMes", () => {
  it("cruza el año hacia atrás y hacia adelante", () => {
    expect(moverMes("2026-01", -1)).toBe("2025-12");
    expect(moverMes("2026-12", 1)).toBe("2027-01");
    expect(moverMes("2026-06", -14)).toBe("2025-04");
  });
});

describe("usoDelPresupuesto", () => {
  it("sin presupuesto no hay barra", () => {
    expect(usoDelPresupuesto(100, null)).toBeNull();
    expect(usoDelPresupuesto(100, 0)).toBeNull();
  });
  it("avisa en ámbar desde el 85 % y en rojo al pasarse", () => {
    expect(usoDelPresupuesto(50, 100)?.tono).toBe("verde");
    expect(usoDelPresupuesto(85, 100)?.tono).toBe("ambar");
    expect(usoDelPresupuesto(100, 100)?.tono).toBe("ambar");
    expect(usoDelPresupuesto(101, 100)).toEqual({ pct: 101, tono: "rojo" });
  });
});

describe("estadoDelFijo", () => {
  const base = {
    activo: true,
    registrado_en_el_mes: false,
    pendiente: false,
  } as GastoFijoSalida;
  it("pausado manda sobre lo demás", () => {
    expect(estadoDelFijo({ ...base, activo: false, pendiente: true })).toBe("inactivo");
  });
  it("registrado, sin registrar o próximo", () => {
    expect(estadoDelFijo({ ...base, registrado_en_el_mes: true })).toBe("registrado");
    expect(estadoDelFijo({ ...base, pendiente: true })).toBe("pendiente");
    expect(estadoDelFijo(base)).toBe("proximo");
  });
});

it("hoyISO rellena con ceros", () => {
  expect(hoyISO(new Date(2026, 0, 5))).toBe("2026-01-05");
});
