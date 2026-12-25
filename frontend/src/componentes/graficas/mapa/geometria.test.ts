import type { Topology } from "topojson-specification";
import { describe, expect, it } from "vitest";

import { nivel } from "./escala";
import { decodificar, encuadre } from "./geometria";

// Tres cuadrados en fila: Bucaramanga (Santander) a la izquierda de Tunja, y Chiscas a su
// derecha, los dos de Boyacá. Sin «transform», las coordenadas de los arcos son absolutas.
const TOPOLOGIA = {
  type: "Topology",
  arcs: [
    [
      [0, 0],
      [0, 1],
    ],
    [
      [0, 1],
      [1, 1],
    ],
    [
      [1, 1],
      [1, 0],
    ],
    [
      [1, 0],
      [0, 0],
    ],
    [
      [0, 1],
      [-1, 1],
      [-1, 0],
      [0, 0],
    ],
    [
      [1, 0],
      [2, 0],
      [2, 1],
      [1, 1],
    ],
  ],
  objects: {
    municipios: {
      type: "GeometryCollection",
      geometries: [
        {
          type: "Polygon",
          arcs: [[0, 1, 2, 3]],
          properties: { codigo: "15001", nombre: "Tunja", dpto: "15" },
        },
        {
          type: "Polygon",
          arcs: [[4, 0]],
          properties: { codigo: "68001", nombre: "Bucaramanga", dpto: "68" },
        },
        {
          type: "Polygon",
          arcs: [[5, 2]],
          properties: { codigo: "15180", nombre: "Chiscas", dpto: "15" },
        },
      ],
    },
  },
} as unknown as Parameters<typeof decodificar>[0] & Topology;

describe("decodificar", () => {
  it("convierte los municipios y saca solo los límites entre departamentos", () => {
    const g = decodificar(TOPOLOGIA);
    expect(g.municipios.features).toHaveLength(3);
    expect(g.nombres.get("15180")).toBe("Chiscas");
    // Solo el arco 0 separa a Boyacá de Santander; el de Tunja y Chiscas no se marca
    expect(g.departamentos).toEqual([
      [
        [0, 0],
        [0, 1],
      ],
    ]);
  });
});

describe("encuadre", () => {
  const g = decodificar(TOPOLOGIA);
  it("sin ventas no hay encuadre", () => {
    expect(encuadre(g, new Set())).toBeNull();
  });
  it("encierra los municipios con margen y un tamaño mínimo", () => {
    expect(encuadre(g, new Set(["15001"]), 2)).toEqual([
      [-0.5, 1.5],
      [1.5, -0.5],
    ]);
  });
});

describe("nivel", () => {
  it("usa la raíz para que los municipios pequeños no se pierdan", () => {
    expect(nivel(0, 100)).toBe(0);
    expect(nivel(100, 100)).toBe(4);
    expect(nivel(4, 100)).toBe(1);
    expect(nivel(25, 100)).toBe(2);
    expect(nivel(5, 0)).toBe(0);
  });
});
