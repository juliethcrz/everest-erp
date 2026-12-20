import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider, createMemoryHistory } from "@tanstack/react-router";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { crearEnrutador } from "@/rutas";
import { limpiarSesion, obtenerSesion } from "@/sesion/almacen";

function json(estado: number, cuerpo: unknown): Response {
  return new Response(JSON.stringify(cuerpo), {
    status: estado,
    headers: { "Content-Type": "application/json" },
  });
}

function abrir(ruta: string) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const enrutador = crearEnrutador(queryClient, createMemoryHistory({ initialEntries: [ruta] }));
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={enrutador} />
    </QueryClientProvider>,
  );
  return enrutador;
}

afterEach(() => {
  limpiarSesion();
  vi.unstubAllGlobals();
});

describe("pantalla de ingreso", () => {
  it("valida el formulario antes de llamar a la API", async () => {
    const fetchFalso = vi.fn((_url: string) => Promise.resolve(json(401, {})));
    vi.stubGlobal("fetch", fetchFalso);
    abrir("/ingresar");

    await userEvent.click(await screen.findByRole("button", { name: "Ingresar" }));

    expect(await screen.findByText("Escribe un correo válido")).toBeInTheDocument();
    expect(screen.getByText("Escribe tu contraseña")).toBeInTheDocument();
    // Solo la renovación automática al abrir; el formulario no se envió
    expect(fetchFalso.mock.calls.map((c) => c[0])).not.toContain("/api/auth/ingresar");
  });

  it("muestra el mensaje de la API si las credenciales no sirven", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => Promise.resolve(json(401, { detail: "Correo o contraseña incorrectos" }))),
    );
    abrir("/ingresar");

    await userEvent.type(await screen.findByLabelText("Correo electrónico"), "lidia@everest.test");
    await userEvent.type(screen.getByLabelText("Contraseña"), "una-clave-cualquiera");
    await userEvent.click(screen.getByRole("button", { name: "Ingresar" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Correo o contraseña incorrectos");
    expect(obtenerSesion().token).toBeNull();
  });

  it("con contraseña temporal lleva a crear una propia", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) =>
        Promise.resolve(
          url === "/api/auth/ingresar"
            ? json(200, {
                token_acceso: "token",
                tipo_token: "bearer",
                expira_en_segundos: 900,
                usuario: {
                  id: "1",
                  nombre: "Nueva Vendedora",
                  correo: "nueva@everest.test",
                  sede_id: null,
                  roles: ["Vendedor"],
                  permisos: ["ventas.ver"],
                  debe_cambiar_contrasena: true,
                },
              })
            : json(401, {}),
        ),
      ),
    );
    const enrutador = abrir("/ingresar");

    await userEvent.type(await screen.findByLabelText("Correo electrónico"), "nueva@everest.test");
    await userEvent.type(screen.getByLabelText("Contraseña"), "temporal-123456");
    await userEvent.click(screen.getByRole("button", { name: "Ingresar" }));

    expect(await screen.findByText("Crea tu contraseña")).toBeInTheDocument();
    expect(enrutador.state.location.pathname).toBe("/cambiar-contrasena");
  });

  it("sin sesión, una pantalla interna manda al ingreso y recuerda a dónde iba", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => Promise.resolve(json(401, {}))),
    );
    const enrutador = abrir("/ventas");

    expect(await screen.findByText("Bienvenido de nuevo")).toBeInTheDocument();
    expect(enrutador.state.location.search).toEqual({ redirigir: "/ventas" });
  });
});
