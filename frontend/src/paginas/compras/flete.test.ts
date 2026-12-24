import { costosConFlete, porcentajeFlete } from "./flete";

describe("reparto del flete", () => {
  const items = [
    { cantidad: 10, costo: 20000 },
    { cantidad: 5, costo: 40000 },
  ];

  it("por valor: cada producto absorbe flete según lo que vale", () => {
    // 400.000 de mercancía, 40.000 de flete: el 10 % encima de cada costo
    expect(costosConFlete(items, 40000, "POR_VALOR")).toEqual([22000, 44000]);
  });

  it("por unidades: el mismo flete por cada unidad", () => {
    expect(costosConFlete(items, 30000, "POR_UNIDADES")).toEqual([22000, 42000]);
  });

  it("sin costos se reparte por unidades", () => {
    expect(costosConFlete([{ cantidad: 4, costo: 0 }], 8000, "POR_VALOR")).toEqual([2000]);
  });

  it("el flete como parte de la mercancía", () => {
    expect(porcentajeFlete(40000, 400000)).toBe(10);
    expect(porcentajeFlete(0, 0)).toBe(0);
  });
});
