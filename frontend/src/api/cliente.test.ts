import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { pedir } from "@/api/cliente";
import { ErrorApi } from "@/api/errores";
import { guardarSesion, limpiarSesion, obtenerSesion } from "@/sesion/almacen";

const USUARIO = {
  id: "00000000-0000-0000-0000-000000000001",
  nombre: "Lidia Maria",
  correo: "lidia@everest.test",
  sede_id: null,
  roles: [],
  permisos: [],
  debe_cambiar_contrasena: false,
};

function json(estado: number, cuerpo: unknown): Response {
  return new Response(JSON.stringify(cuerpo), {
    status: estado,
    headers: { "Content-Type": "application/json" },
  });
}

const sesionNueva = (token: string) => ({
  token_acceso: token,
  tipo_token: "bearer",
  expira_en_segundos: 900,
  usuario: USUARIO,
});

let llamadas: { url: string; autorizacion: string | null }[];

function simularApi(responder: (url: string, token: string | null) => Response) {
  llamadas = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string, opciones?: RequestInit) => {
      const token = new Headers(opciones?.headers).get("Authorization");
      llamadas.push({ url, autorizacion: token });
      return Promise.resolve(responder(url, token));
    }),
  );
}

beforeEach(() => {
  guardarSesion("token-viejo", USUARIO);
});

afterEach(() => {
  limpiarSesion();
  vi.unstubAllGlobals();
});

describe("cliente de la API", () => {
  it("manda el token y entrega el JSON", async () => {
    simularApi(() => json(200, { estado: "ok" }));

    await expect(pedir("/api/algo")).resolves.toEqual({ estado: "ok" });
    expect(llamadas[0]?.autorizacion).toBe("Bearer token-viejo");
  });

  it("con el token vencido renueva la sesión y repite la petición", async () => {
    simularApi((url, token) => {
      if (url === "/api/auth/renovar") return json(200, sesionNueva("token-nuevo"));
      return token === "Bearer token-nuevo" ? json(200, [1, 2]) : json(401, {});
    });

    await expect(pedir("/api/ventas")).resolves.toEqual([1, 2]);
    expect(obtenerSesion().token).toBe("token-nuevo");
  });

  it("si varias peticiones vencen a la vez, renueva una sola vez", async () => {
    simularApi((url, token) => {
      if (url === "/api/auth/renovar") return json(200, sesionNueva("token-nuevo"));
      return token === "Bearer token-nuevo" ? json(200, {}) : json(401, {});
    });

    await Promise.all([pedir("/api/a"), pedir("/api/b"), pedir("/api/c")]);

    // Dos renovaciones seguidas con el mismo token la API las toma como robo
    expect(llamadas.filter((l) => l.url === "/api/auth/renovar")).toHaveLength(1);
  });

  it("si la renovación falla, cierra la sesión local", async () => {
    simularApi(() => json(401, { detail: "Sesión no válida o vencida" }));

    await expect(pedir("/api/ventas")).rejects.toBeInstanceOf(ErrorApi);
    expect(obtenerSesion().token).toBeNull();
  });

  it("credenciales malas al ingresar no intentan renovar", async () => {
    simularApi(() => json(401, { detail: "Correo o contraseña incorrectos" }));

    await expect(pedir("/api/auth/ingresar", { method: "POST" })).rejects.toThrow(
      "Correo o contraseña incorrectos",
    );
    expect(llamadas).toHaveLength(1);
  });

  it("traduce los errores de validación a una frase", async () => {
    simularApi(() =>
      json(422, {
        detail: [{ loc: ["body", "valor"], msg: "Value error, El valor no puede ser negativo" }],
      }),
    );

    await expect(pedir("/api/gastos")).rejects.toThrow("El valor no puede ser negativo");
  });
});
