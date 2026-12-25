import { useQueryClient } from "@tanstack/react-query";
import { Dialog } from "radix-ui";
import { Search } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import {
  useInventarioProductosEnBodega,
  useInventarioRegistrarAjuste,
} from "@/api/generado/inventario/inventario";
import type { ProductoEnBodega } from "@/api/generado/modelos";
import { aNumero, pesos } from "@/lib/formato";
import { useDemorado } from "@/lib/useDemorado";
import { cn } from "@/lib/utils";

interface Props {
  sedeId: string;
  inicial: ProductoEnBodega | null;
  alCerrar: () => void;
}

const CAMPO =
  "h-11 w-full rounded-xl border bg-background px-3.5 text-sm outline-none focus:border-primary focus:ring-4 focus:ring-primary/15";
const MOTIVOS = {
  ENTRADA: ["Conteo físico: sobrante", "Mercancía recibida sin factura"],
  SALIDA: ["Conteo físico: faltante", "Producto dañado", "Muestra u obsequio"],
};

/**
 * Para lo que no entra por una compra ni sale por una venta (RF-038). El stock nunca se
 * escribe a mano: el ajuste queda en el kardex con su motivo y quién lo hizo.
 */
export function AjusteInventario({ sedeId, inicial, alCerrar }: Props) {
  const [producto, setProducto] = useState<ProductoEnBodega | null>(inicial);
  const [texto, setTexto] = useState("");
  const [tipo, setTipo] = useState<"ENTRADA" | "SALIDA">("SALIDA");
  const [cantidad, setCantidad] = useState(1);
  const [costo, setCosto] = useState(
    inicial?.costo_promedio ? Math.round(aNumero(inicial.costo_promedio)) : 0,
  );
  const [motivo, setMotivo] = useState("");
  const buscar = useDemorado(texto.trim(), 250);
  const opciones = useInventarioProductosEnBodega(
    { sede_id: sedeId, buscar, limite: 6 },
    { query: { enabled: !producto && buscar.length >= 2 } },
  );
  const consultas = useQueryClient();
  const ajustar = useInventarioRegistrarAjuste();

  const entra = tipo === "ENTRADA";
  const saldo = producto ? producto.cantidad + (entra ? cantidad : -cantidad) : 0;
  const falta = !producto
    ? "Seleccione el producto"
    : cantidad < 1
      ? "Indique la cantidad"
      : !entra && saldo < 0
        ? `Existencias disponibles: ${String(producto.cantidad)} unidades`
        : entra && costo <= 0
          ? "Indique el costo unitario"
          : motivo.trim().length < 5
            ? "Indique el motivo"
            : null;

  const guardar = () => {
    if (!producto || falta) return;
    ajustar.mutate(
      {
        data: {
          sede_id: sedeId,
          variante_id: producto.variante_id,
          tipo,
          cantidad,
          motivo: motivo.trim(),
          ...(entra && { costo_unitario: costo }),
        },
      },
      {
        onSuccess: (r) => {
          toast.success(`Ajuste registrado. Nuevo saldo de ${producto.nombre}: ${String(r.saldo)}`);
          void consultas.invalidateQueries();
          alCerrar();
        },
        onError: (error) => {
          toast.error(
            error instanceof ErrorApi ? error.message : "No fue posible registrar el ajuste",
          );
        },
      },
    );
  };

  return (
    <Dialog.Root
      open
      onOpenChange={(abierto) => {
        if (!abierto) alCerrar();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-foreground/40" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 max-h-[92dvh] w-[min(92vw,500px)] -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-[20px] bg-card p-6 shadow-3">
          <Dialog.Title className="text-lg font-medium">Ajustar inventario</Dialog.Title>
          <Dialog.Description className="mt-1 text-sm text-muted-foreground">
            Se registra en el kardex con el motivo y el usuario. Las compras y las ventas no se
            ajustan desde aquí.
          </Dialog.Description>
          <form
            className="mt-5 grid gap-4"
            onSubmit={(e) => {
              e.preventDefault();
              guardar();
            }}
          >
            {producto ? (
              <div className="flex items-center gap-3 rounded-2xl border border-[#d6e2f8] bg-[#f7f9fe] px-4 py-3 dark:border-white/10 dark:bg-white/[0.04]">
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">
                    {[producto.nombre, producto.detalle].filter(Boolean).join(" · ")}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {producto.sku} · hay {producto.cantidad}
                  </p>
                </div>
                {!inicial && (
                  <button
                    type="button"
                    onClick={() => {
                      setProducto(null);
                    }}
                    className="h-8 rounded-full border bg-card px-3 text-xs"
                  >
                    Cambiar
                  </button>
                )}
              </div>
            ) : (
              <div className="relative">
                <label className="flex h-11 items-center gap-2.5 rounded-xl border bg-background px-3.5 text-sm focus-within:border-primary">
                  <Search className="size-4 text-muted-foreground" aria-hidden="true" />
                  <span className="sr-only">Buscar producto</span>
                  <input
                    value={texto}
                    onChange={(e) => {
                      setTexto(e.target.value);
                    }}
                    placeholder="Nombre o código del producto…"
                    autoFocus
                    className="min-w-0 flex-1 bg-transparent outline-none"
                  />
                </label>
                {(opciones.data?.elementos.length ?? 0) > 0 && (
                  <ul className="absolute inset-x-0 top-full z-10 mt-1 rounded-xl border bg-card p-1 shadow-3">
                    {opciones.data?.elementos.map((p) => (
                      <li key={p.variante_id}>
                        <button
                          type="button"
                          onClick={() => {
                            setProducto(p);
                            if (p.costo_promedio) setCosto(Math.round(aNumero(p.costo_promedio)));
                          }}
                          className="flex w-full items-center justify-between gap-3 rounded-lg px-3 py-2 text-left text-sm hover:bg-muted"
                        >
                          <span className="truncate">
                            {[p.nombre, p.detalle].filter(Boolean).join(" · ")}
                          </span>
                          <span className="shrink-0 text-xs text-muted-foreground">
                            hay {p.cantidad}
                          </span>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}

            <div
              role="group"
              aria-label="Tipo de ajuste"
              className="flex gap-0.5 rounded-full bg-muted p-1"
            >
              {(["SALIDA", "ENTRADA"] as const).map((t) => (
                <button
                  key={t}
                  type="button"
                  aria-pressed={tipo === t}
                  onClick={() => {
                    setTipo(t);
                  }}
                  className={cn(
                    "h-[38px] flex-1 rounded-full text-sm",
                    tipo === t ? "bg-card font-medium shadow-1" : "text-muted-foreground",
                  )}
                >
                  {t === "SALIDA" ? "Salida" : "Entrada"}
                </button>
              ))}
            </div>

            <div className="grid grid-cols-2 gap-3">
              <label className="grid gap-1.5 text-sm font-medium">
                Cantidad
                <input
                  inputMode="numeric"
                  value={cantidad || ""}
                  onChange={(e) => {
                    setCantidad(Number(e.target.value.replace(/\D/g, "").slice(0, 5)));
                  }}
                  className={CAMPO}
                />
              </label>
              {entra ? (
                <label className="grid gap-1.5 text-sm font-medium">
                  Costo unitario
                  <input
                    inputMode="numeric"
                    value={costo ? costo.toLocaleString("es-CO") : ""}
                    placeholder="$ 0"
                    onChange={(e) => {
                      setCosto(Number(e.target.value.replace(/\D/g, "").slice(0, 10)));
                    }}
                    className={CAMPO}
                  />
                </label>
              ) : (
                <div className="grid gap-1.5 text-sm font-medium">
                  Costo
                  <p className="flex h-11 items-center rounded-xl bg-muted px-3.5 text-[13px] font-normal text-muted-foreground">
                    De los lotes más antiguos
                  </p>
                </div>
              )}
            </div>

            <div className="grid gap-1.5">
              <label htmlFor="motivo-ajuste" className="text-sm font-medium">
                Motivo
              </label>
              <div className="flex flex-wrap gap-1.5">
                {MOTIVOS[tipo].map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => {
                      setMotivo(m);
                    }}
                    className={cn(
                      "rounded-full border px-3 py-1 text-xs",
                      motivo === m
                        ? "border-[#13254a] bg-[#13254a] text-white dark:bg-white dark:text-[#13254a]"
                        : "bg-card hover:bg-muted",
                    )}
                  >
                    {m}
                  </button>
                ))}
              </div>
              <textarea
                id="motivo-ajuste"
                rows={2}
                maxLength={300}
                value={motivo}
                onChange={(e) => {
                  setMotivo(e.target.value);
                }}
                placeholder="Descripción breve del ajuste"
                className="w-full resize-none rounded-xl border bg-background px-3.5 py-2.5 text-sm outline-none focus:border-primary"
              />
            </div>

            {producto && (
              <p className="rounded-xl bg-muted px-3.5 py-2.5 text-[13px]">
                Quedarán <b>{Math.max(saldo, 0)}</b> unidades
                {entra && costo > 0 && <> · entran {pesos(costo * cantidad)} al inventario</>}
              </p>
            )}

            <div className="flex items-center justify-end gap-2">
              {falta && <span className="mr-auto text-xs text-muted-foreground">{falta}</span>}
              <Dialog.Close type="button" className="h-10 rounded-full border px-4 text-sm">
                Cancelar
              </Dialog.Close>
              <button
                type="submit"
                disabled={Boolean(falta) || ajustar.isPending}
                className="h-10 rounded-full bg-[#0e0f11] px-4 text-sm font-medium text-white disabled:opacity-50 dark:bg-white dark:text-[#0e0f11]"
              >
                {ajustar.isPending ? "Guardando…" : "Registrar ajuste"}
              </button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
