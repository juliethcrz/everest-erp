import type {
  CotizacionPedido,
  MedioPago,
  ProductoParaVender,
  VentaCrear,
} from "@/api/generado/modelos";

/** Una línea del carrito. El precio y los totales los da la cotización del servidor. */
export interface Linea {
  producto: ProductoParaVender;
  cantidad: number;
  descuento: { tipo: "pct" | "valor"; valor: number };
}

export interface Pago {
  medio: MedioPago;
  /** Solo cuenta cuando el pago se reparte en dos medios. */
  valor: number;
}

export interface Borrador {
  clienteId: string | null;
  lineas: Linea[];
  forma: "CONTADO" | "CREDITO";
  usarSaldo: boolean;
  pagos: Pago[];
  /** Lo que paga hoy en una venta a crédito. */
  abono: number;
  observaciones: string;
}

export const BORRADOR_VACIO: Borrador = {
  clienteId: null,
  lineas: [],
  forma: "CONTADO",
  usarSaldo: false,
  pagos: [{ medio: "EFECTIVO", valor: 0 }],
  abono: 0,
  observaciones: "",
};

export type Accion =
  | { tipo: "cliente"; id: string | null }
  | { tipo: "agregar"; producto: ProductoParaVender }
  | { tipo: "cantidad"; varianteId: string; cantidad: number }
  | { tipo: "descuento"; varianteId: string; descuento: Linea["descuento"] }
  | { tipo: "quitar"; varianteId: string }
  | { tipo: "forma"; forma: Borrador["forma"] }
  | { tipo: "usarSaldo"; usar: boolean }
  | { tipo: "pagos"; pagos: Pago[] }
  | { tipo: "abono"; valor: number }
  | { tipo: "observaciones"; texto: string }
  | { tipo: "reiniciar" };

const tope = (n: number, max: number) => Math.max(1, Math.min(Math.round(n) || 1, max));

export function reducir(b: Borrador, a: Accion): Borrador {
  switch (a.tipo) {
    case "cliente":
      // Otro cliente: el saldo a favor que se iba a usar era del anterior
      return { ...b, clienteId: a.id, usarSaldo: false };
    case "agregar": {
      const ya = b.lineas.find((l) => l.producto.variante_id === a.producto.variante_id);
      if (ya) {
        return reducir(b, {
          tipo: "cantidad",
          varianteId: ya.producto.variante_id,
          cantidad: ya.cantidad + 1,
        });
      }
      const linea: Linea = {
        producto: a.producto,
        cantidad: 1,
        descuento: { tipo: "pct", valor: 0 },
      };
      return { ...b, lineas: [...b.lineas, linea] };
    }
    case "cantidad":
      return {
        ...b,
        lineas: b.lineas.map((l) =>
          l.producto.variante_id === a.varianteId ? { ...l, cantidad: tope(a.cantidad, 1000) } : l,
        ),
      };
    case "descuento":
      return {
        ...b,
        lineas: b.lineas.map((l) =>
          l.producto.variante_id === a.varianteId
            ? { ...l, descuento: { tipo: a.descuento.tipo, valor: Math.max(0, a.descuento.valor) } }
            : l,
        ),
      };
    case "quitar":
      return { ...b, lineas: b.lineas.filter((l) => l.producto.variante_id !== a.varianteId) };
    case "forma":
      return {
        ...b,
        forma: a.forma,
        pagos: [b.pagos[0] ?? { medio: "EFECTIVO", valor: 0 }],
        abono: 0,
      };
    case "usarSaldo":
      return { ...b, usarSaldo: a.usar };
    case "pagos":
      return { ...b, pagos: a.pagos.slice(0, 2) };
    case "abono":
      return { ...b, abono: Math.max(0, Math.round(a.valor)) };
    case "observaciones":
      return { ...b, observaciones: a.texto.slice(0, 500) };
    case "reiniciar":
      return BORRADOR_VACIO;
  }
}

/** Lo que se le pide al servidor para cotizar: solo productos, cantidades y descuentos. */
export function pedidoDeCotizacion(b: Borrador, sedeId: string): CotizacionPedido {
  return {
    sede_id: sedeId,
    items: b.lineas.map((l) => ({
      variante_id: l.producto.variante_id,
      cantidad: l.cantidad,
      ...(l.descuento.tipo === "pct"
        ? { descuento_pct: l.descuento.valor }
        : { descuento_valor: l.descuento.valor }),
    })),
  };
}

export interface Cuentas {
  /** Saldo a favor que se usa. */
  saldo: number;
  porCobrar: number;
  /** Lo que se paga hoy, en plata. */
  pagaHoy: number;
  /** Lo que queda en Cartera. */
  fiado: number;
}

/** Cómo se reparte el total: saldo a favor, lo que paga hoy y lo que queda fiado. */
export function cuentas(b: Borrador, total: number, saldoDisponible: number): Cuentas {
  const saldo = b.usarSaldo ? Math.min(saldoDisponible, total) : 0;
  const porCobrar = Math.max(0, total - saldo);
  if (b.forma === "CONTADO") return { saldo, porCobrar, pagaHoy: porCobrar, fiado: 0 };
  const pagaHoy = Math.min(b.abono, porCobrar);
  return { saldo, porCobrar, pagaHoy, fiado: porCobrar - pagaHoy };
}

export interface DatosCliente {
  saldoAFavor: number;
  deuda: number;
  cupo: number | null;
  puedeExcederCupo: boolean;
}

/** Lo que falta para poder confirmar, en palabras; vacío si todo está listo. */
export function pendientes(
  b: Borrador,
  c: Cuentas,
  cliente: DatosCliente | null,
  cotizacionValida: boolean,
): string[] {
  const falta: string[] = [];
  if (!b.clienteId || !cliente) falta.push("Seleccione el cliente");
  if (!b.lineas.length) falta.push("Agregue al menos un producto");
  else if (!cotizacionValida) falta.push("Revise los productos marcados");
  if (b.forma === "CONTADO" && b.pagos.length === 2 && c.porCobrar > 0) {
    const suma = b.pagos.reduce((s, p) => s + p.valor, 0);
    if (b.pagos.some((p) => p.valor <= 0) || suma !== c.porCobrar) {
      falta.push("Los dos pagos deben sumar el total a recaudar");
    }
    if (b.pagos[0]?.medio === b.pagos[1]?.medio) falta.push("Use dos medios de pago distintos");
  }
  if (b.forma === "CREDITO" && cliente) {
    if (c.porCobrar > 0 && c.fiado === 0)
      falta.push("El pago cubre el total: regístrela de contado");
    else if (!cliente.puedeExcederCupo) {
      if (!cliente.cupo) falta.push("El cliente no tiene cupo de crédito");
      else if (cliente.deuda + c.fiado > cliente.cupo) falta.push("La venta supera el cupo");
    }
  }
  return falta;
}

/** El cuerpo de POST /api/ventas. */
export function armarVenta(b: Borrador, sedeId: string, c: Cuentas): VentaCrear {
  const base = {
    ...pedidoDeCotizacion(b, sedeId),
    cliente_id: b.clienteId ?? "",
    forma_pago: b.forma,
    saldo_aplicado: c.saldo,
    ...(b.observaciones.trim() && { observaciones: b.observaciones.trim() }),
  };
  const medio = b.pagos[0]?.medio ?? "EFECTIVO";
  if (b.forma === "CREDITO") {
    return { ...base, ...(c.pagaHoy > 0 && { pagos: [{ medio_pago: medio, valor: c.pagaHoy }] }) };
  }
  if (c.porCobrar === 0) return base;
  if (b.pagos.length === 2) {
    return { ...base, pagos: b.pagos.map((p) => ({ medio_pago: p.medio, valor: p.valor })) };
  }
  return { ...base, medio_pago: medio };
}

/** Fecha de vencimiento del crédito, como la calcula Cartera: hoy más los días del cliente. */
export function vencimiento(dias: number, desde = new Date()): string {
  const f = new Date(desde);
  f.setDate(f.getDate() + dias);
  return f.toLocaleDateString("es-CO", { day: "numeric", month: "short" });
}

/** Ruta del historial; como texto, porque las pantallas del menú se registran al vuelo. */
export const HISTORIAL: string = "/ventas";
