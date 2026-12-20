import { describe, expect, it } from "vitest";

import { iniciales, saludo } from "@/lib/texto";
import { destinoSeguro } from "@/sesion/acciones";

describe("textos", () => {
  it.each([
    ["Lidia Maria", "LM"],
    ["Lidya Julieth Lozano Cruz", "LC"],
    ["ana", "A"],
    ["  ", "?"],
  ])("iniciales de «%s»", (nombre, esperado) => {
    expect(iniciales(nombre)).toBe(esperado);
  });

  it("saluda según la hora", () => {
    expect(saludo(8)).toBe("Buenos días");
    expect(saludo(15)).toBe("Buenas tardes");
    expect(saludo(21)).toBe("Buenas noches");
  });
});

describe("redirección después de ingresar", () => {
  it.each([
    ["/ventas?mes=2026-12", "/ventas?mes=2026-12"],
    [undefined, "/"],
    ["https://sitio-falso.com", "/"],
    ["//sitio-falso.com", "/"],
  ])("«%s» lleva a «%s»", (destino, esperado) => {
    expect(destinoSeguro(destino)).toBe(esperado);
  });
});
