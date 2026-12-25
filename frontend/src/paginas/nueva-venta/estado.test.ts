import type { ProductoParaVender } from "@/api/generado/modelos";

import { BORRADOR_VACIO, armarVenta, cuentas, pendientes, reducir, type Borrador } from "./estado";

const sabana: ProductoParaVender = {
  variante_id: "v1",
  sku: "SAB-1",
  nombre: "Sábana",
  detalle: "Doble",
  precio: "100000.00",
  iva_pct: "0",
  disponible: 5,
  stock_minimo: 1,
};
const cliente = { saldoAFavor: 40000, deuda: 100000, cupo: 500000, puedeExcederCupo: false };

const con = (...cambios: Partial<Borrador>[]): Borrador =>
  Object.assign({}, BORRADOR_VACIO, { clienteId: "c1" }, ...cambios) as Borrador;

describe("borrador de la venta", () => {
  it("agregar dos veces el mismo producto suma una unidad", () => {
    let b = reducir(BORRADOR_VACIO, { tipo: "agregar", producto: sabana });
    b = reducir(b, { tipo: "agregar", producto: sabana });
    expect(b.lineas).toHaveLength(1);
    expect(b.lineas[0]?.cantidad).toBe(2);
  });

  it("la cantidad nunca baja de uno", () => {
    let b = reducir(BORRADOR_VACIO, { tipo: "agregar", producto: sabana });
    b = reducir(b, { tipo: "cantidad", varianteId: "v1", cantidad: 0 });
    expect(b.lineas[0]?.cantidad).toBe(1);
  });

  it("cambiar de cliente deja de usar el saldo a favor", () => {
    const b = reducir(con({ usarSaldo: true }), { tipo: "cliente", id: "c2" });
    expect(b.usarSaldo).toBe(false);
  });
});

describe("cuentas", () => {
  it("de contado se cobra el total menos el saldo a favor", () => {
    expect(cuentas(con({ usarSaldo: true }), 488500, 40000)).toEqual({
      saldo: 40000,
      porCobrar: 448500,
      pagaHoy: 448500,
      fiado: 0,
    });
  });

  it("a crédito queda fiado lo que no abona hoy", () => {
    const c = cuentas(con({ forma: "CREDITO", usarSaldo: true, abono: 100000 }), 488500, 40000);
    expect(c.fiado).toBe(348500);
  });

  it("el saldo a favor no pasa del total", () => {
    expect(cuentas(con({ usarSaldo: true }), 30000, 40000).saldo).toBe(30000);
  });
});

describe("lo que falta para confirmar", () => {
  it("sin cliente ni productos", () => {
    const b = { ...BORRADOR_VACIO };
    expect(pendientes(b, cuentas(b, 0, 0), null, true)).toEqual([
      "Seleccione el cliente",
      "Agregue al menos un producto",
    ]);
  });

  it("el crédito respeta el cupo", () => {
    const b = con({
      forma: "CREDITO",
      lineas: [{ producto: sabana, cantidad: 1, descuento: { tipo: "pct", valor: 0 } }],
    });
    expect(pendientes(b, cuentas(b, 450000, 0), cliente, true)).toContain(
      "La venta supera el cupo",
    );
    expect(pendientes(b, cuentas(b, 400000, 0), cliente, true)).toEqual([]);
  });

  it("los dos pagos deben sumar lo que se cobra", () => {
    const b = con({
      lineas: [{ producto: sabana, cantidad: 1, descuento: { tipo: "pct", valor: 0 } }],
      pagos: [
        { medio: "EFECTIVO", valor: 50000 },
        { medio: "NEQUI", valor: 40000 },
      ],
    });
    expect(pendientes(b, cuentas(b, 100000, 0), cliente, true)).toContain(
      "Los dos pagos deben sumar el total a recaudar",
    );
  });
});

describe("cuerpo de la venta", () => {
  const lineas = [
    { producto: sabana, cantidad: 2, descuento: { tipo: "valor" as const, valor: 20000 } },
  ];

  it("de contado con un solo medio", () => {
    const b = con({ lineas, pagos: [{ medio: "NEQUI", valor: 0 }] });
    expect(armarVenta(b, "s1", cuentas(b, 180000, 0))).toEqual({
      sede_id: "s1",
      cliente_id: "c1",
      forma_pago: "CONTADO",
      saldo_aplicado: 0,
      medio_pago: "NEQUI",
      items: [{ variante_id: "v1", cantidad: 2, descuento_valor: 20000 }],
    });
  });

  it("a crédito con abono va en pagos", () => {
    const b = con({
      lineas,
      forma: "CREDITO",
      abono: 50000,
      pagos: [{ medio: "NEQUI", valor: 0 }],
    });
    const venta = armarVenta(b, "s1", cuentas(b, 180000, 0));
    expect(venta.pagos).toEqual([{ medio_pago: "NEQUI", valor: 50000 }]);
    expect(venta.medio_pago).toBeUndefined();
  });
});
