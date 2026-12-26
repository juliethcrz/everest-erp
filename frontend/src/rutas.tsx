import type { QueryClient } from "@tanstack/react-query";
import {
  Outlet,
  type RouterHistory,
  createRootRouteWithContext,
  createRoute,
  createRouter,
  lazyRouteComponent,
  redirect,
} from "@tanstack/react-router";
import { Toaster } from "sonner";
import { z } from "zod";

import { TODAS_LAS_OPCIONES } from "@/navegacion/menu";
import { NoEncontrada } from "@/paginas/NoEncontrada";
import { asegurarSesion, tienePermiso } from "@/sesion/acciones";
import { obtenerSesion } from "@/sesion/almacen";

interface Contexto {
  queryClient: QueryClient;
}

const raiz = createRootRouteWithContext<Contexto>()({
  component: () => (
    <>
      <Outlet />
      <Toaster position="top-right" richColors closeButton />
    </>
  ),
  notFoundComponent: NoEncontrada,
});

// --- Sin sesión -------------------------------------------------------------------

const ingresarRuta = createRoute({
  getParentRoute: () => raiz,
  path: "/ingresar",
  validateSearch: z.object({
    redirigir: z.string().optional(),
    aviso: z.string().optional(),
  }),
  // Si la cookie de renovación sigue viva, no tiene sentido pedir la contraseña
  beforeLoad: async () => {
    if (await asegurarSesion()) throw redirect({ to: "/" });
  },
  component: lazyRouteComponent(() => import("@/paginas/acceso/Ingreso"), "Ingreso"),
});

const recuperarRuta = createRoute({
  getParentRoute: () => raiz,
  path: "/recuperar",
  component: lazyRouteComponent(() => import("@/paginas/acceso/Recuperar"), "Recuperar"),
});

const restablecerRuta = createRoute({
  getParentRoute: () => raiz,
  path: "/restablecer",
  validateSearch: z.object({ token: z.string().optional() }),
  component: lazyRouteComponent(() => import("@/paginas/acceso/Restablecer"), "Restablecer"),
});

// --- Con sesión -------------------------------------------------------------------

const cambiarContrasenaRuta = createRoute({
  getParentRoute: () => raiz,
  path: "/cambiar-contrasena",
  beforeLoad: async () => {
    if (!(await asegurarSesion())) throw redirect({ to: "/ingresar" });
  },
  component: lazyRouteComponent(
    () => import("@/paginas/acceso/CambiarContrasena"),
    "CambiarContrasena",
  ),
});

/** Todas las pantallas internas pasan por aquí: sesión válida y contraseña definitiva. */
const app = createRoute({
  getParentRoute: () => raiz,
  id: "app",
  beforeLoad: async ({ location }) => {
    if (!(await asegurarSesion())) {
      throw redirect({ to: "/ingresar", search: { redirigir: location.href } });
    }
    if (obtenerSesion().usuario?.debe_cambiar_contrasena) {
      throw redirect({ to: "/cambiar-contrasena" });
    }
  },
  component: lazyRouteComponent(() => import("@/componentes/marco/Marco"), "Marco"),
});

const inicioRuta = createRoute({
  getParentRoute: () => app,
  path: "/",
  // Quien no ve el tablero (un vendedor, por ejemplo) arranca en su primera pantalla
  beforeLoad: () => {
    const { usuario } = obtenerSesion();
    if (tienePermiso(usuario, "dashboard.ver")) return;
    const primera = TODAS_LAS_OPCIONES.find(
      (o) => o.ruta !== "/" && tienePermiso(usuario, o.permiso),
    );
    if (primera) throw redirect({ to: primera.ruta });
  },
  component: lazyRouteComponent(() => import("@/paginas/tablero/Tablero"), "Tablero"),
});

// Cada pantalla se descarga cuando se abre por primera vez: el ingreso no carga el
// código del resto de la aplicación
const EnConstruccionPerezosa = lazyRouteComponent(
  () => import("@/paginas/EnConstruccion"),
  "EnConstruccion",
);

// Las pantallas ya construidas; las demás muestran «en construcción»
const CONSTRUIDAS: Record<string, ReturnType<typeof lazyRouteComponent>> = {
  "/configuracion": lazyRouteComponent(() => import("@/paginas/Configuracion"), "Configuracion"),
  "/ventas": lazyRouteComponent(() => import("@/paginas/ventas/Ventas"), "Ventas"),
  "/inventario": lazyRouteComponent(() => import("@/paginas/inventario/Inventario"), "Inventario"),
  "/cartera": lazyRouteComponent(() => import("@/paginas/cartera/Cartera"), "Cartera"),
  "/compras": lazyRouteComponent(() => import("@/paginas/compras/Compras"), "Compras"),
  "/clientes": lazyRouteComponent(() => import("@/paginas/clientes/Clientes"), "Clientes"),
  "/gastos": lazyRouteComponent(() => import("@/paginas/gastos/Gastos"), "Gastos"),
  "/inteligencia": lazyRouteComponent(
    () => import("@/paginas/inteligencia/Inteligencia"),
    "Inteligencia",
  ),
  "/proyecciones": lazyRouteComponent(
    () => import("@/paginas/proyecciones/Proyecciones"),
    "Proyecciones",
  ),
  "/proveedores": lazyRouteComponent(
    () => import("@/paginas/proveedores/Proveedores"),
    "Proveedores",
  ),
  "/bitacora": lazyRouteComponent(() => import("@/paginas/bitacora/Bitacora"), "Bitacora"),
  "/usuarios": lazyRouteComponent(() => import("@/paginas/usuarios/Usuarios"), "Usuarios"),
  "/reportes": lazyRouteComponent(() => import("@/paginas/reportes/Reportes"), "Reportes"),
  "/estadisticas": lazyRouteComponent(
    () => import("@/paginas/estadisticas/Estadisticas"),
    "Estadisticas",
  ),
};

// Cada opción del menú es una ruta; sin el permiso, se vuelve al inicio
const pantallas = TODAS_LAS_OPCIONES.filter((o) => o.ruta !== "/").map((opcion) =>
  createRoute({
    getParentRoute: () => app,
    path: opcion.ruta,
    beforeLoad: () => {
      if (!tienePermiso(obtenerSesion().usuario, opcion.permiso)) throw redirect({ to: "/" });
    },
    component: CONSTRUIDAS[opcion.ruta] ?? EnConstruccionPerezosa,
    staticData: { titulo: opcion.titulo },
  }),
);

// Nueva venta (pantalla 3): cuelga de Ventas pero tiene su propio permiso
const nuevaVentaRuta = createRoute({
  getParentRoute: () => app,
  path: "/ventas/nueva",
  beforeLoad: () => {
    if (!tienePermiso(obtenerSesion().usuario, "ventas.crear")) throw redirect({ to: "/" });
  },
  component: lazyRouteComponent(() => import("@/paginas/nueva-venta/NuevaVenta"), "NuevaVenta"),
  staticData: { titulo: "Nueva venta" },
});

const arbol = raiz.addChildren([
  ingresarRuta,
  recuperarRuta,
  restablecerRuta,
  cambiarContrasenaRuta,
  app.addChildren([inicioRuta, ...pantallas, nuevaVentaRuta]),
]);

export function crearEnrutador(queryClient: QueryClient, history?: RouterHistory) {
  return createRouter({
    routeTree: arbol,
    context: { queryClient },
    ...(history && { history }),
    defaultPreload: "intent",
    scrollRestoration: true,
  });
}

declare module "@tanstack/react-router" {
  interface Register {
    router: ReturnType<typeof crearEnrutador>;
  }
  interface StaticDataRouteOption {
    titulo?: string;
  }
}
