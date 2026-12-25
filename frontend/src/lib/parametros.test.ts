import { describe, expect, it } from "vitest";

import { entre } from "./parametros";

describe("entre", () => {
  const vistas = ["pedir", "ordenes", "pagar"] as const;
  it("acepta solo valores conocidos", () => {
    expect(entre("ordenes", vistas, "pedir")).toBe("ordenes");
    expect(entre("<script>", vistas, "pedir")).toBe("pedir");
    expect(entre(null, vistas, "pedir")).toBe("pedir");
  });
});
