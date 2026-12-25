import { describe, expect, it } from "vitest";

import type { UsuarioActual } from "@/api/generado/modelos";
import { menuVisible } from "@/navegacion/menu";

function usuario(...permisos: string[]): UsuarioActual {
  return {
    id: "00000000-0000-0000-0000-000000000001",
    nombre: "Lidia Maria",
    correo: "lidia@everest.test",
    sede_id: null,
    roles: ["Administradora"],
    permisos,
    debe_cambiar_contrasena: false,
  };
}

const rutas = (grupos: ReturnType<typeof menuVisible>) =>
  grupos.flatMap((g) => g.opciones.map((o) => o.ruta));

describe("menú según permisos y módulos", () => {
  it("una vendedora solo ve lo que su rol le permite", () => {
    const grupos = menuVisible(usuario("ventas.ver", "terceros.ver"), new Set());

    expect(rutas(grupos)).toEqual(["/ventas", "/clientes", "/proveedores"]);
  });

  it("un grupo sin opciones no aparece", () => {
    const grupos = menuVisible(usuario("ventas.ver"), new Set());

    expect(grupos.map((g) => g.titulo)).toEqual([undefined]);
  });

  it("un módulo apagado se esconde aunque haya permiso", () => {
    const duena = usuario("cartera.ver", "estadisticas.ver", "gastos.ver");

    const conTodo = rutas(menuVisible(duena, new Set()));
    const sinCartera = rutas(menuVisible(duena, new Set(["CARTERA"])));

    expect(conTodo).toContain("/cartera");
    expect(sinCartera).not.toContain("/cartera");
    expect(sinCartera).toContain("/gastos");
  });

  it("las pantallas de análisis piden también ver costos", () => {
    const sinCostos = rutas(
      menuVisible(usuario("estadisticas.ver", "inteligencia.simular"), new Set()),
    );
    const conCostos = rutas(
      menuVisible(usuario("estadisticas.ver", "inteligencia.simular", "costos.ver"), new Set()),
    );

    expect(sinCostos).not.toContain("/estadisticas");
    expect(sinCostos).not.toContain("/inteligencia");
    expect(conCostos).toEqual(expect.arrayContaining(["/estadisticas", "/inteligencia"]));
  });

  it("sin sesión no hay menú", () => {
    expect(menuVisible(null, new Set())).toEqual([]);
  });
});
