import type { OpcionMenu } from "@/navegacion/menu";

/** Otras palabras con las que alguien busca cada pantalla. */
const SINONIMOS: Record<string, string[]> = {
  "/": ["inicio", "resumen", "dashboard", "indicadores", "meta"],
  "/ventas": ["vender", "factura", "facturas", "pedido", "registrar venta"],
  "/inventario": ["productos", "stock", "existencias", "bodega", "kardex"],
  "/clientes": ["clientas", "terceros", "contactos"],
  "/proveedores": ["proveedor", "samytex", "terceros"],
  "/cartera": ["deudores", "cobrar", "cobros", "abonos", "mora", "recibos"],
  "/gastos": ["gasto", "egresos", "arriendo", "servicios"],
  "/compras": ["compra", "pedido a proveedor", "mercancia"],
  "/estadisticas": ["graficas", "analisis", "reportes de ventas"],
  "/inteligencia": ["simulador", "recomendaciones", "precios"],
  "/proyecciones": ["proyeccion", "pronostico", "flujo futuro"],
  "/reportes": ["informes", "pdf", "excel", "contador"],
  "/configuracion": ["ajustes", "logo", "empresa", "modulos"],
  "/usuarios": ["permisos", "roles", "personas"],
  "/bitacora": ["auditoria", "historial", "registro"],
};

/** Minúsculas y sin tildes: «Estadísticas» y «estadisticas» son lo mismo. */
export function normalizar(texto: string): string {
  return texto
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .trim();
}

/** Las pantallas que coinciden: primero las que empiezan por lo escrito, luego el resto. */
export function buscarPantallas(opciones: OpcionMenu[], consulta: string): OpcionMenu[] {
  const q = normalizar(consulta);
  if (!q) return [];
  const puntaje = (o: OpcionMenu) => {
    const titulo = normalizar(o.titulo);
    if (titulo.startsWith(q)) return 0;
    if (titulo.includes(q)) return 1;
    if ((SINONIMOS[o.ruta] ?? []).some((s) => normalizar(s).includes(q))) return 2;
    return 3;
  };
  return opciones
    .map((o) => ({ o, p: puntaje(o) }))
    .filter(({ p }) => p < 3)
    .sort((a, b) => a.p - b.p)
    .map(({ o }) => o);
}
