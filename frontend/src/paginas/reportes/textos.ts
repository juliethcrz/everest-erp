import { Boxes, type LucideIcon, Landmark, ReceiptText, ShieldCheck, Users } from "lucide-react";

import type { Formato, GrupoInforme, Tipo } from "@/api/generado/modelos";
import { aNumero, pesos, porcentaje } from "@/lib/formato";

export const GRUPO: Record<
  GrupoInforme,
  { nombre: string; descripcion: string; Icono: LucideIcon; tono: string }
> = {
  FINANCIEROS: {
    nombre: "Estados financieros",
    descripcion: "Resultados, situación financiera y flujos de efectivo",
    Icono: Landmark,
    tono: "bg-[#e8effd] text-[#2563d9] dark:bg-[#2563d9]/25 dark:text-[#9bb8f0]",
  },
  OPERACION: {
    nombre: "Operación",
    descripcion: "Ventas, compras y gastos del período",
    Icono: ReceiptText,
    tono: "bg-[#e6f5ec] text-[#1f7a45] dark:bg-[#1f7a45]/25 dark:text-[#7fd6a4]",
  },
  INVENTARIO: {
    nombre: "Inventario",
    descripcion: "Existencias valorizadas y movimientos",
    Icono: Boxes,
    tono: "bg-[#fdf3e1] text-[#a25e0b] dark:bg-[#a25e0b]/25 dark:text-[#f4c983]",
  },
  CLIENTES: {
    nombre: "Clientes y cartera",
    descripcion: "Antigüedad de saldos y segmentación",
    Icono: Users,
    tono: "bg-[#f1ecfe] text-[#7c5cf0] dark:bg-[#7c5cf0]/25 dark:text-[#c4b8fb]",
  },
  CONTROL: {
    nombre: "Control interno",
    descripcion: "Trazabilidad de las acciones de los usuarios",
    Icono: ShieldCheck,
    tono: "bg-muted text-muted-foreground",
  },
};

export const ORDEN_DE_GRUPOS: GrupoInforme[] = [
  "FINANCIEROS",
  "OPERACION",
  "INVENTARIO",
  "CLIENTES",
  "CONTROL",
];

export const FORMATO: Record<Formato, { nombre: string; extension: string }> = {
  PDF: { nombre: "PDF", extension: "pdf" },
  EXCEL: { nombre: "Excel", extension: "xlsx" },
};

/** Una celda de informe, escrita según su tipo. */
export function celda(valor: string | null, tipo: Tipo): string {
  if (valor === null || valor === "") return "—";
  switch (tipo) {
    case "PESOS":
      return pesos(valor);
    case "PORCENTAJE":
      return porcentaje(valor);
    case "ENTERO":
      return new Intl.NumberFormat("es-CO").format(aNumero(valor));
    case "FECHA":
      return new Date(`${valor.slice(0, 10)}T12:00:00`).toLocaleDateString("es-CO");
    case "FECHA_HORA":
      return new Date(valor).toLocaleString("es-CO", {
        dateStyle: "short",
        timeStyle: "short",
      });
    default:
      return valor;
  }
}

/** Alineación de una columna: las cifras a la derecha. */
export function alaDerecha(tipo: Tipo): boolean {
  return tipo === "PESOS" || tipo === "PORCENTAJE" || tipo === "ENTERO";
}

/** «2026-11» → «noviembre de 2026»; con mayúscula inicial para encabezar una celda. */
export function periodoLargo(mes: string, mayuscula = false): string {
  const fecha = new Date(Number(mes.slice(0, 4)), Number(mes.slice(5, 7)) - 1, 1);
  const texto = fecha.toLocaleDateString("es-CO", { month: "long", year: "numeric" });
  return mayuscula ? texto.charAt(0).toUpperCase() + texto.slice(1) : texto;
}

export const PATRON_CORREO = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
