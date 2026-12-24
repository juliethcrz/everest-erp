import { useMutation, useQueryClient } from "@tanstack/react-query";
import { HandCoins } from "lucide-react";
import { Dialog } from "radix-ui";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import {
  comprasPagarCuenta,
  useComprasListarPorPagar,
} from "@/api/generado/cuentas-por-pagar/cuentas-por-pagar";
import type { CuentaPorPagarSalida, MedioPago } from "@/api/generado/modelos";
import { Cargando, ErrorDeCarga, SinDatos } from "@/componentes/tarjetas/Tarjeta";
import { aNumero, pesos } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { nombreDelMedio } from "../ventas/textos";
import { fecha, plazoDePago } from "./textos";

const MEDIOS: MedioPago[] = ["TRANSFERENCIA", "NEQUI", "DAVIPLATA", "EFECTIVO"];

function Pagar({ cuenta, alCerrar }: { cuenta: CuentaPorPagarSalida; alCerrar: () => void }) {
  const saldo = Math.round(aNumero(cuenta.saldo));
  const [valor, setValor] = useState(saldo);
  const [medio, setMedio] = useState<MedioPago>("TRANSFERENCIA");
  const [referencia, setReferencia] = useState("");
  const [clave] = useState(() => crypto.randomUUID());
  const consultas = useQueryClient();
  const pagar = useMutation({
    mutationFn: () =>
      comprasPagarCuenta(
        cuenta.id,
        { valor, medio_pago: medio, ...(referencia.trim() && { referencia: referencia.trim() }) },
        { headers: { "Idempotency-Key": clave } },
      ),
    onSuccess: () => {
      toast.success(
        valor >= saldo
          ? `La factura de ${cuenta.proveedor} quedó pagada`
          : `Pago de ${pesos(valor)} registrado`,
      );
      void consultas.invalidateQueries();
      alCerrar();
    },
    onError: (e) => {
      toast.error(e instanceof ErrorApi ? e.message : "No se pudo registrar el pago");
    },
  });
  const valido = valor > 0 && valor <= saldo;
  return (
    <Dialog.Root
      open
      onOpenChange={(a) => {
        if (!a) alCerrar();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-foreground/40" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 w-[min(92vw,440px)] -translate-x-1/2 -translate-y-1/2 rounded-[20px] bg-card p-6 shadow-3">
          <Dialog.Title className="text-lg font-medium">Pagar a {cuenta.proveedor}</Dialog.Title>
          <Dialog.Description className="mt-1 text-sm text-muted-foreground">
            {cuenta.compra_numero}
            {cuenta.factura_proveedor && ` · factura ${cuenta.factura_proveedor}`} · se debe{" "}
            {pesos(cuenta.saldo)}
          </Dialog.Description>
          <form
            className="mt-5 grid gap-4"
            onSubmit={(e) => {
              e.preventDefault();
              if (valido) pagar.mutate();
            }}
          >
            <label className="grid gap-1.5 text-sm font-medium">
              Valor
              <input
                inputMode="numeric"
                value={valor ? valor.toLocaleString("es-CO") : ""}
                onChange={(e) => {
                  setValor(Number(e.target.value.replace(/\D/g, "").slice(0, 10)));
                }}
                className="h-[50px] rounded-[14px] border bg-background px-4 text-lg outline-none focus:border-primary"
              />
            </label>
            <div role="group" aria-label="Medio de pago" className="flex flex-wrap gap-2">
              {MEDIOS.map((m) => (
                <button
                  key={m}
                  type="button"
                  aria-pressed={medio === m}
                  onClick={() => {
                    setMedio(m);
                  }}
                  className={cn(
                    "h-9 rounded-full px-3.5 text-[13px]",
                    medio === m
                      ? "bg-[#13254a] text-white dark:bg-white dark:text-[#13254a]"
                      : "border bg-card hover:bg-muted",
                  )}
                >
                  {nombreDelMedio(m)}
                </button>
              ))}
            </div>
            <label className="grid gap-1.5 text-sm font-medium">
              <span>
                Referencia <span className="font-normal text-muted-foreground">(opcional)</span>
              </span>
              <input
                value={referencia}
                maxLength={60}
                onChange={(e) => {
                  setReferencia(e.target.value);
                }}
                placeholder="Número de la transferencia"
                className="h-11 rounded-xl border bg-background px-3.5 text-sm outline-none focus:border-primary"
              />
            </label>
            <p className="rounded-xl bg-muted px-3.5 py-2.5 text-[13px]">
              {valor >= saldo
                ? "La factura queda pagada."
                : `Quedarán ${pesos(saldo - valor)} por pagar.`}
            </p>
            <div className="flex justify-end gap-2">
              <Dialog.Close type="button" className="h-10 rounded-full border px-4 text-sm">
                Cancelar
              </Dialog.Close>
              <button
                type="submit"
                disabled={!valido || pagar.isPending}
                className="h-10 rounded-full bg-[#0e0f11] px-4 text-sm font-medium text-white disabled:opacity-50 dark:bg-white dark:text-[#0e0f11]"
              >
                {pagar.isPending ? "Registrando…" : "Registrar pago"}
              </button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

/** Lo que Everest le debe a sus proveedores, de lo que vence primero a lo último. */
export function PorPagar({ puedePagar }: { puedePagar: boolean }) {
  const [pagando, setPagando] = useState<CuentaPorPagarSalida | null>(null);
  const { data, isPending, error } = useComprasListarPorPagar({ estado: "PENDIENTE", limite: 50 });
  if (isPending) return <Cargando />;
  if (error) return <ErrorDeCarga error={error} />;
  const cuentas = [...data.elementos].sort((a, b) => a.dias_para_vencer - b.dias_para_vencer);
  if (!cuentas.length) return <SinDatos>No se le debe nada a ningún proveedor.</SinDatos>;
  return (
    <>
      <ul className="mt-4 grid gap-2.5">
        {cuentas.map((c) => {
          const pagado = aNumero(c.valor_inicial)
            ? (aNumero(c.pagado) / aNumero(c.valor_inicial)) * 100
            : 0;
          const vencida = c.dias_para_vencer < 0;
          return (
            <li
              key={c.id}
              className="flex flex-wrap items-center gap-x-5 gap-y-3 rounded-2xl border px-4 py-3.5"
            >
              <div className="min-w-[180px] flex-1">
                <p className="text-sm font-medium">{c.proveedor}</p>
                <p className="text-xs text-muted-foreground">
                  {c.compra_numero}
                  {c.factura_proveedor && ` · factura ${c.factura_proveedor}`} ·{" "}
                  {fecha(c.fecha_compra)}
                </p>
              </div>
              <div className="w-full max-w-[200px] min-w-[140px] flex-1">
                <div className="flex justify-between text-xs text-muted-foreground">
                  <span>Pagado {pesos(c.pagado)}</span>
                  <span>de {pesos(c.valor_inicial)}</span>
                </div>
                <div
                  aria-hidden="true"
                  className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-muted"
                >
                  <span
                    className="block h-full rounded-full bg-[#3dbe8b]"
                    style={{ width: `${String(pagado)}%` }}
                  />
                </div>
              </div>
              <div className="w-36 text-right">
                <p className="text-sm">{pesos(c.saldo)}</p>
                <p
                  className={cn(
                    "text-xs",
                    vencida
                      ? "text-[#c23030] dark:text-destructive"
                      : c.dias_para_vencer <= 7
                        ? "text-[#a25e0b] dark:text-alerta"
                        : "text-muted-foreground",
                  )}
                >
                  {plazoDePago(c.dias_para_vencer)}
                </p>
              </div>
              {puedePagar && (
                <button
                  type="button"
                  onClick={() => {
                    setPagando(c);
                  }}
                  className="inline-flex h-9 items-center gap-1.5 rounded-full bg-[#0e0f11] px-3.5 text-[13px] text-white hover:opacity-90 dark:bg-white dark:text-[#0e0f11]"
                >
                  <HandCoins className="size-4" aria-hidden="true" />
                  Pagar
                </button>
              )}
            </li>
          );
        })}
      </ul>
      {pagando && (
        <Pagar
          cuenta={pagando}
          alCerrar={() => {
            setPagando(null);
          }}
        />
      )}
    </>
  );
}
