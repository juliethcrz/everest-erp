import { haceCuanto, nivelDeStock, nombreDelOrigen } from "./textos";

describe("textos de inventario", () => {
  it("el nivel de stock se mide contra el doble del mínimo", () => {
    expect(nivelDeStock(0, 5)).toBe(0);
    expect(nivelDeStock(5, 5)).toBe(50);
    expect(nivelDeStock(40, 5)).toBe(100);
    expect(nivelDeStock(3, 0)).toBe(100);
  });

  it("dice hace cuánto fue la última venta", () => {
    const hoy = new Date("2026-12-24T12:00:00-05:00");
    expect(haceCuanto(null, hoy)).toBe("Sin ventas en 90 días");
    expect(haceCuanto("2026-12-24T09:00:00-05:00", hoy)).toBe("Vendido hoy");
    expect(haceCuanto("2026-12-14T09:00:00-05:00", hoy)).toBe("Vendido hace 10 días");
    expect(haceCuanto("2026-10-20T09:00:00-05:00", hoy)).toBe("Vendido hace 2 meses");
  });

  it("nombra el origen de un lote aunque no lo conozca", () => {
    expect(nombreDelOrigen("COMPRA")).toBe("Compra");
    expect(nombreDelOrigen("PRUEBA_X")).toBe("Prueba x");
  });
});
