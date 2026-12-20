import { aNumero, mesCorto, pesos, pesosCortos, porcentaje, rangoDeFechas } from "./formato";

describe("formato", () => {
  it("lee los decimales que manda la API como texto", () => {
    expect(aNumero("5160000.50")).toBe(5160000.5);
    expect(aNumero(null)).toBe(0);
    expect(aNumero("no es número")).toBe(0);
  });

  it("escribe pesos con puntos de miles y menos tipográfico", () => {
    expect(pesos("5160000")).toBe("$5.160.000");
    expect(pesos(-340000)).toBe("−$340.000");
  });

  it("acorta millones y miles", () => {
    expect(pesosCortos(5160000)).toBe("$5,16M");
    expect(pesosCortos(760000)).toBe("$760k");
    expect(pesosCortos(-340000)).toBe("−$340k");
    expect(pesosCortos(900)).toBe("$900");
  });

  it("escribe porcentajes con coma decimal", () => {
    expect(porcentaje("38.4")).toBe("38,4%");
    expect(porcentaje(74, 0)).toBe("74%");
  });

  it("nombra meses y rangos", () => {
    expect(mesCorto("2026-10")).toBe("Oct");
    expect(rangoDeFechas("2026-10-01", "2026-10-20")).toBe("1 oct – 20 oct 2026");
    expect(rangoDeFechas("2026-10-20", "2026-10-20")).toBe("20 oct 2026");
  });
});
