import {
  BarChart3,
  Boxes,
  ClipboardList,
  FileText,
  LayoutDashboard,
  Lightbulb,
  LineChart,
  type LucideIcon,
  Receipt,
  Settings,
  ShoppingBag,
  ShoppingCart,
  Truck,
  UserCog,
  Users,
  Wallet,
} from "lucide-react";

import type { CodigoModulo, UsuarioActual } from "@/api/generado/modelos";
import { tienePermiso } from "@/sesion/acciones";

export interface OpcionMenu {
  ruta: string;
  titulo: string;
  icono: LucideIcon;
  /** Permiso que pide la API para esta pantalla. Sin él, la opción no aparece. */
  permiso?: string;
  /** Otro permiso que la API exige además, como ver costos en las pantallas de análisis. */
  tambien?: string;
  /** Módulo activable del que depende (RF-004). Apagado, la opción no aparece. */
  modulo?: CodigoModulo;
}

export interface GrupoMenu {
  titulo?: string;
  opciones: OpcionMenu[];
}

/** El menú de los mockups, con lo que pide cada opción para mostrarse. */
export const MENU: GrupoMenu[] = [
  {
    opciones: [
      { ruta: "/", titulo: "Tablero", icono: LayoutDashboard, permiso: "dashboard.ver" },
      { ruta: "/ventas", titulo: "Ventas", icono: ShoppingCart, permiso: "ventas.ver" },
      { ruta: "/inventario", titulo: "Inventario", icono: Boxes, permiso: "inventario.ver" },
      { ruta: "/clientes", titulo: "Clientes", icono: Users, permiso: "terceros.ver" },
      { ruta: "/proveedores", titulo: "Proveedores", icono: Truck, permiso: "terceros.ver" },
      {
        ruta: "/cartera",
        titulo: "Cartera",
        icono: Wallet,
        permiso: "cartera.ver",
        modulo: "CARTERA",
      },
      { ruta: "/gastos", titulo: "Gastos", icono: Receipt, permiso: "gastos.ver" },
      { ruta: "/compras", titulo: "Compras", icono: ShoppingBag, permiso: "compras.registrar" },
    ],
  },
  {
    titulo: "Análisis",
    opciones: [
      {
        ruta: "/estadisticas",
        titulo: "Estadísticas",
        icono: BarChart3,
        permiso: "estadisticas.ver",
        tambien: "costos.ver",
        modulo: "ANALITICA",
      },
      {
        ruta: "/inteligencia",
        titulo: "Inteligencia",
        icono: Lightbulb,
        permiso: "inteligencia.simular",
        tambien: "costos.ver",
        modulo: "INTELIGENCIA",
      },
      {
        ruta: "/proyecciones",
        titulo: "Proyecciones",
        icono: LineChart,
        permiso: "proyecciones.ver",
        tambien: "costos.ver",
        modulo: "PLANEACION",
      },
      { ruta: "/reportes", titulo: "Reportes", icono: FileText, permiso: "reportes.generar" },
    ],
  },
  {
    titulo: "Sistema",
    opciones: [
      {
        ruta: "/configuracion",
        titulo: "Configuración",
        icono: Settings,
        permiso: "configuracion.gestionar",
      },
      { ruta: "/usuarios", titulo: "Usuarios", icono: UserCog, permiso: "usuarios.gestionar" },
      { ruta: "/bitacora", titulo: "Bitácora", icono: ClipboardList, permiso: "bitacora.ver" },
    ],
  },
];

/**
 * Lo que esta persona puede ver: quita las opciones sin permiso o de módulos apagados, y
 * los grupos que quedan vacíos. Mientras los módulos no han cargado se asumen encendidos.
 */
export function menuVisible(
  usuario: UsuarioActual | null,
  modulosApagados: ReadonlySet<string>,
): GrupoMenu[] {
  return MENU.map((grupo) => ({
    ...grupo,
    opciones: grupo.opciones.filter(
      (opcion) =>
        tienePermiso(usuario, opcion.permiso) &&
        tienePermiso(usuario, opcion.tambien) &&
        !(opcion.modulo && modulosApagados.has(opcion.modulo)),
    ),
  })).filter((grupo) => grupo.opciones.length > 0);
}

export const TODAS_LAS_OPCIONES: OpcionMenu[] = MENU.flatMap((grupo) => grupo.opciones);
