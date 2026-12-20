import { acumular, enlaceWhatsApp, finDelArco } from "./calculos";

describe("acumular", () => {
  it("suma la serie paso a paso", () => {
    expect(acumular([1, 2, 3])).toEqual([1, 3, 6]);
    expect(acumular([])).toEqual([]);
  });
});

describe("finDelArco", () => {
  it("empieza a la izquierda, sube al centro y termina a la derecha", () => {
    expect(finDelArco(0)).toEqual({ x: 20, y: 110 });
    const mitad = finDelArco(50);
    expect(mitad.x).toBeCloseTo(110);
    expect(mitad.y).toBeCloseTo(20);
    expect(finDelArco(100).x).toBeCloseTo(200);
  });

  it("no se sale del medidor con avances fuera de rango", () => {
    expect(finDelArco(150)).toEqual(finDelArco(100));
    expect(finDelArco(-5)).toEqual(finDelArco(0));
  });
});

describe("enlaceWhatsApp", () => {
  const deudor = { nombre: "María Fernanda Rojas", celular: "310 555 1234", deuda: "380000" };

  it("agrega el indicativo de Colombia y escribe el recordatorio", () => {
    const enlace = enlaceWhatsApp(deudor);
    expect(enlace).toMatch(/^https:\/\/wa\.me\/573105551234\?text=/);
    expect(decodeURIComponent(enlace ?? "")).toContain("Hola María");
    expect(decodeURIComponent(enlace ?? "")).toContain("$380.000");
  });

  it("no arma enlace sin un celular completo", () => {
    expect(enlaceWhatsApp({ ...deudor, celular: null })).toBeNull();
    expect(enlaceWhatsApp({ ...deudor, celular: "12345" })).toBeNull();
  });
});
