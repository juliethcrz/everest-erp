import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider } from "@tanstack/react-router";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { ErrorApi } from "@/api/errores";
import { aplicarTema } from "@/lib/tema";
import { crearEnrutador } from "@/rutas";
import { suscribirse, obtenerSesion } from "@/sesion/almacen";

import "@fontsource-variable/inter";
import "@fontsource-variable/montserrat";
import "@/index.css";

// Antes de pintar nada: así no hay un destello claro al abrir en modo oscuro
aplicarTema();

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      // Un 4xx no se arregla reintentando: solo se reintentan fallas de red y del servidor
      retry: (intentos, error) =>
        intentos < 2 && !(error instanceof ErrorApi && error.estado < 500),
    },
  },
});

const enrutador = crearEnrutador(queryClient);

// Si la sesión se pierde (vence o se cierra en otra pestaña), se vuelve al ingreso y no
// queda en memoria nada de lo consultado
let habiaSesion = Boolean(obtenerSesion().token);
suscribirse(() => {
  const hay = Boolean(obtenerSesion().token);
  if (habiaSesion && !hay) {
    queryClient.clear();
    void enrutador.invalidate();
  }
  habiaSesion = hay;
});

const raiz = document.getElementById("raiz");
if (!raiz) throw new Error("Falta el elemento #raiz en index.html");

createRoot(raiz).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={enrutador} />
    </QueryClientProvider>
  </StrictMode>,
);
