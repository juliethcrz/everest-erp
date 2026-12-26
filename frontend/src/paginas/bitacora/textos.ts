const ENTIDAD: Record<string, string> = {
  Usuario: "Usuarios",
  Tercero: "Clientes y proveedores",
  ReciboPago: "Recibos de pago",
  Venta: "Ventas",
  Variante: "Variantes de producto",
  Producto: "Productos",
  PagoProveedor: "Pagos a proveedores",
  Gasto: "Gastos",
  Compra: "Compras",
  AjusteImpulsor: "Impulsores de proyección",
  SupuestosProyeccion: "Decisiones de proyección",
  Sistema: "Sistema",
  Presupuesto: "Presupuesto de gastos",
  OrdenCompra: "Órdenes de compra",
  Modulo: "Módulos",
  Importacion: "Importaciones",
  Empresa: "Configuración de la empresa",
  DevolucionCompra: "Devoluciones de compra",
  Adjunto: "Archivos adjuntos",
};

const ACCION: Record<
  string,
  { nombre: string; tono: "verde" | "azul" | "rojo" | "ambar" | "gris" }
> = {
  CREAR: { nombre: "Creación", tono: "verde" },
  ACTUALIZAR: { nombre: "Modificación", tono: "azul" },
  GUARDAR: { nombre: "Modificación", tono: "azul" },
  ANULAR: { nombre: "Anulación", tono: "rojo" },
  ELIMINAR: { nombre: "Eliminación", tono: "rojo" },
  RETIRAR: { nombre: "Retiro", tono: "ambar" },
  ACTIVAR: { nombre: "Activación", tono: "verde" },
  INGRESO: { nombre: "Ingreso", tono: "gris" },
  INGRESO_FALLIDO: { nombre: "Ingreso fallido", tono: "ambar" },
  CAMBIAR_CONTRASENA: { nombre: "Cambio de contraseña", tono: "gris" },
  RESTABLECER_CONTRASENA: { nombre: "Restablecimiento de contraseña", tono: "ambar" },
  RESTABLECER_DESDE_CONSOLA: { nombre: "Restablecimiento por consola", tono: "ambar" },
  SOLICITAR_RECUPERACION: { nombre: "Solicitud de recuperación", tono: "gris" },
  IMPORTAR: { nombre: "Importación", tono: "azul" },
  REINICIAR: { nombre: "Reinicio de datos", tono: "rojo" },
  RESTAURAR: { nombre: "Restauración", tono: "ambar" },
};

export const TONO = {
  verde: "bg-[#e6f5ec] text-[#1f7a45] dark:bg-[#1f7a45]/25 dark:text-[#7fd6a4]",
  azul: "bg-[#e8effd] text-[#2563d9] dark:bg-[#2563d9]/25 dark:text-[#9bb8f0]",
  rojo: "bg-[#fdecec] text-[#c23030] dark:bg-[#c23030]/25 dark:text-[#f19a9a]",
  ambar: "bg-[#fdf3e1] text-[#a25e0b] dark:bg-[#a25e0b]/25 dark:text-[#f4c983]",
  gris: "bg-muted text-muted-foreground",
} as const;

/** «PagoProveedor» → «Pagos a proveedores»; las que no están en la lista, separadas. */
export function nombreEntidad(entidad: string): string {
  if (ENTIDAD[entidad]) return ENTIDAD[entidad];
  const separado = entidad.replace(/([a-z])([A-Z])/g, "$1 $2").toLowerCase();
  return separado.charAt(0).toUpperCase() + separado.slice(1);
}

export function accion(codigo: string): { nombre: string; tono: keyof typeof TONO } {
  if (ACCION[codigo]) return ACCION[codigo];
  const texto = codigo.replace(/_/g, " ").toLowerCase();
  return { nombre: texto.charAt(0).toUpperCase() + texto.slice(1), tono: "gris" };
}

/** Las diferencias entre el antes y el después, campo por campo. */
export function cambios(
  antes: Record<string, unknown> | null,
  despues: Record<string, unknown> | null,
): { campo: string; antes: string; despues: string }[] {
  const texto = (v: unknown): string => {
    if (v === undefined || v === null || v === "") return "—";
    if (typeof v === "string") return v;
    if (typeof v === "number" || typeof v === "boolean") return String(v);
    return JSON.stringify(v);
  };
  const campos = [...new Set([...Object.keys(antes ?? {}), ...Object.keys(despues ?? {})])];
  return campos
    .map((campo) => ({
      campo: campo.replace(/_/g, " "),
      antes: texto(antes?.[campo]),
      despues: texto(despues?.[campo]),
    }))
    .filter((c) => c.antes !== c.despues);
}
