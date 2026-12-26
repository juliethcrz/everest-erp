import { describe, expect, it } from "vitest";

import { accion, cambios, nombreEntidad } from "./textos";

describe("textos de la bitácora", () => {
  it("nombra las entidades y las acciones", () => {
    expect(nombreEntidad("PagoProveedor")).toBe("Pagos a proveedores");
    expect(nombreEntidad("CuentaPorCobrar")).toBe("Cuenta por cobrar");
    expect(accion("ANULAR")).toEqual({ nombre: "Anulación", tono: "rojo" });
    expect(accion("ALGO_NUEVO").nombre).toBe("Algo nuevo");
  });

  it("muestra solo los campos que cambiaron", () => {
    expect(
      cambios({ meta: "7000000", nombre: "Everest" }, { meta: "8500000", nombre: "Everest" }),
    ).toEqual([{ campo: "meta", antes: "7000000", despues: "8500000" }]);
    expect(cambios(null, { valor: 12 })).toEqual([{ campo: "valor", antes: "—", despues: "12" }]);
  });
});
