import { describe, expect, it } from "vitest";

import { calor, cambio, opcionesDelSelector, puntos, textoSobreCalor } from "./textos";

describe("cambio", () => {
  it("sin comparación no muestra nada", () => {
    expect(cambio(null)).toBeUndefined();
  });
  it("subir es bueno, salvo cuando se mira al revés", () => {
    expect(cambio("12.4")).toEqual({ texto: "↑ 12%", tipo: "bueno" });
    expect(cambio("-4")).toEqual({ texto: "↓ 4%", tipo: "malo" });
    expect(cambio("8", true)?.tipo).toBe("malo");
    expect(cambio("0")?.tipo).toBe("neutro");
  });
});

describe("puntos", () => {
  it("lleva el signo y una cifra decimal", () => {
    expect(puntos("2.14")).toBe("+2,1 pts");
    expect(puntos("-0.8")).toBe("−0,8 pts");
    expect(puntos(null)).toBeNull();
  });
});

describe("calor", () => {
  it("nunca queda del todo transparente salvo sin dato", () => {
    expect(calor(null)).toBe("transparent");
    expect(calor(0)).toBe("rgb(46 124 246 / 0.06)");
    expect(calor(100)).toBe("rgb(46 124 246 / 1.00)");
    expect(textoSobreCalor(80)).toBe("text-white");
    expect(textoSobreCalor(20)).toBe("text-foreground");
  });
});

describe("opcionesDelSelector", () => {
  const meses = ["2026-12", "2026-11", "2026-10", "2026-09", "2025-12"];
  it("un año o un trimestre aparece una sola vez, con su mes más reciente", () => {
    expect(opcionesDelSelector(meses, "ANIO")).toEqual([
      { mes: "2026-12", texto: "2026" },
      { mes: "2025-12", texto: "2025" },
    ]);
    expect(opcionesDelSelector(meses, "TRIMESTRE").map((o) => o.texto)).toEqual([
      "Trimestre 4 de 2026",
      "Trimestre 3 de 2026",
      "Trimestre 4 de 2025",
    ]);
    expect(opcionesDelSelector(meses, "MES")).toHaveLength(5);
  });
});
