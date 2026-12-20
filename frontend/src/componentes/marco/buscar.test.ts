import { LayoutDashboard } from "lucide-react";

import type { OpcionMenu } from "@/navegacion/menu";

import { buscarPantallas, normalizar } from "./buscar";

const o = (ruta: string, titulo: string): OpcionMenu => ({ ruta, titulo, icono: LayoutDashboard });
const OPCIONES = [
  o("/", "Tablero"),
  o("/cartera", "Cartera"),
  o("/estadisticas", "Estadísticas"),
  o("/clientes", "Clientes"),
];

describe("buscarPantallas", () => {
  it("ignora tildes y mayúsculas", () => {
    expect(normalizar("  Estadísticas ")).toBe("estadisticas");
    expect(buscarPantallas(OPCIONES, "ESTADIS").map((x) => x.ruta)).toEqual(["/estadisticas"]);
  });

  it("encuentra por otras palabras", () => {
    expect(buscarPantallas(OPCIONES, "deudores").map((x) => x.ruta)).toEqual(["/cartera"]);
  });

  it("pone primero lo que empieza igual", () => {
    expect(
      buscarPantallas(OPCIONES, "c")
        .map((x) => x.ruta)
        .slice(0, 2),
    ).toEqual(["/cartera", "/clientes"]);
  });

  it("no devuelve nada sin consulta", () => {
    expect(buscarPantallas(OPCIONES, "  ")).toEqual([]);
  });
});
