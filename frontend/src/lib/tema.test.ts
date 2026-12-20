import { afterEach, describe, expect, it } from "vitest";

import { aplicarTema, cambiarTema, temaActual } from "@/lib/tema";

afterEach(() => {
  localStorage.clear();
  document.documentElement.classList.remove("dark");
});

describe("tema claro y oscuro", () => {
  it("sin preferencia guardada arranca en claro", () => {
    expect(temaActual()).toBe("claro");
  });

  it("el cambio se recuerda y se aplica a toda la página", () => {
    cambiarTema("oscuro");

    expect(localStorage.getItem("everest-tema")).toBe("oscuro");
    expect(document.documentElement).toHaveClass("dark");

    cambiarTema("claro");
    expect(document.documentElement).not.toHaveClass("dark");
  });

  it("al abrir de nuevo, aplica lo que se eligió la última vez", () => {
    localStorage.setItem("everest-tema", "oscuro");

    aplicarTema();

    expect(document.documentElement).toHaveClass("dark");
  });
});
