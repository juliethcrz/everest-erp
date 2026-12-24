import { Link } from "@tanstack/react-router";
import { Check, CreditCard, Lock, Plus, X } from "lucide-react";
import type { Dispatch } from "react";

import type { Cotizacion, MedioPago } from "@/api/generado/modelos";
import { FondoMontana } from "@/componentes/tarjetas/FondoMontana";
import { pesos, porcentaje } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { type Accion, type Borrador, type Cuentas, HISTORIAL, vencimiento } from "./estado";
import { Aviso, Paso } from "./Paso";
import { nombreDelMedio } from "../ventas/textos";

export interface ClienteDelPago {
  saldoAFavor: number;
  cupoDisponible: number | null;
  diasCredito: number;
}

interface Props {
  borrador: Borrador;
  despachar: Dispatch<Accion>;
  cotizacion: Cotizacion | undefined;
  cuentas: Cuentas;
  cliente: ClienteDelPago | null;
  pendientes: string[];
  enviando: boolean;
  alConfirmar: () => void;
  className?: string;
}

const MEDIOS: MedioPago[] = ["EFECTIVO", "NEQUI", "DAVIPLATA", "TRANSFERENCIA", "TARJETA"];

export function PasoPago(p: Props) {
  const { borrador: b, despachar, cotizacion, cuentas: c, cliente } = p;
  const total = cotizacion ? Number(cotizacion.total) : 0;
  const credito = b.forma === "CREDITO";
  const repartido = !credito && b.pagos.length === 2;

  return (
    <Paso
      numero={3}
      titulo="Pago"
      subtitulo="Contado, crédito o las dos cosas"
      className={p.className}
    >
      <Etiqueta>Forma de pago</Etiqueta>
      <div
        role="group"
        aria-label="Forma de pago"
        className="flex gap-0.5 rounded-full bg-muted p-1"
      >
        {(["CONTADO", "CREDITO"] as const).map((f) => (
          <button
            key={f}
            type="button"
            aria-pressed={b.forma === f}
            onClick={() => {
              despachar({ tipo: "forma", forma: f });
            }}
            className={cn(
              "h-[38px] flex-1 rounded-full text-sm",
              b.forma === f ? "bg-card font-medium shadow-1" : "text-muted-foreground",
            )}
          >
            {f === "CONTADO" ? "Contado" : "Crédito"}
          </button>
        ))}
      </div>

      {cliente && cliente.saldoAFavor > 0 && (
        <label
          className={cn(
            "mt-4 flex cursor-pointer items-start gap-3 rounded-[14px] border px-3.5 py-3",
            b.usarSaldo &&
              "border-[#c9d7f2] bg-[#f7f9fe] dark:border-white/15 dark:bg-white/[0.04]",
          )}
        >
          <input
            type="checkbox"
            checked={b.usarSaldo}
            onChange={(e) => {
              despachar({ tipo: "usarSaldo", usar: e.target.checked });
            }}
            className="mt-0.5 size-4 accent-[#2563d9]"
          />
          <span>
            <span className="block text-sm font-medium">Usar el saldo a favor</span>
            <span className="mt-0.5 block text-xs text-muted-foreground">
              Tiene {pesos(cliente.saldoAFavor)} disponibles
            </span>
          </span>
        </label>
      )}

      {credito && (
        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
          <CampoPesos
            etiqueta="Abono de hoy"
            valor={b.abono}
            alCambiar={(v) => {
              despachar({ tipo: "abono", valor: v });
            }}
          />
          <div>
            <Etiqueta>Vence</Etiqueta>
            <p className="flex h-[50px] items-center rounded-[14px] border bg-muted/60 px-4 text-[15px] whitespace-nowrap">
              {cliente
                ? `${vencimiento(cliente.diasCredito)} · ${String(cliente.diasCredito)} días`
                : "—"}
            </p>
          </div>
        </div>
      )}

      {(!credito || b.abono > 0) && c.porCobrar > 0 && (
        <div className="mt-4">
          <Etiqueta>
            {credito ? "Medio del abono" : repartido ? "Pago repartido" : "Medio de pago"}
          </Etiqueta>
          {repartido ? (
            <div className="grid gap-2">
              {b.pagos.map((pago, i) => (
                <div key={i} className="flex items-center gap-2">
                  <select
                    aria-label={`Medio ${String(i + 1)}`}
                    value={pago.medio}
                    onChange={(e) => {
                      despachar({
                        tipo: "pagos",
                        pagos: b.pagos.map((x, j) =>
                          j === i ? { ...x, medio: e.target.value as MedioPago } : x,
                        ),
                      });
                    }}
                    className="h-11 rounded-full border bg-card px-3.5 text-sm"
                  >
                    {MEDIOS.map((m) => (
                      <option key={m} value={m}>
                        {nombreDelMedio(m)}
                      </option>
                    ))}
                  </select>
                  <CampoPesos
                    etiqueta={`Valor ${String(i + 1)}`}
                    oculta
                    valor={pago.valor}
                    alCambiar={(v) => {
                      // El segundo medio completa lo que falta para no hacer la resta a mano
                      const otros = b.pagos.map((x, j) =>
                        j === i
                          ? { ...x, valor: v }
                          : { ...x, valor: Math.max(0, c.porCobrar - v) },
                      );
                      despachar({ tipo: "pagos", pagos: otros });
                    }}
                  />
                </div>
              ))}
              <button
                type="button"
                onClick={() => {
                  despachar({ tipo: "pagos", pagos: b.pagos.slice(0, 1) });
                }}
                className="inline-flex items-center gap-1.5 self-start text-[13px] text-muted-foreground hover:text-foreground"
              >
                <X className="size-3.5" aria-hidden="true" />
                Pagar con un solo medio
              </button>
            </div>
          ) : (
            <div role="group" aria-label="Medio de pago" className="flex flex-wrap gap-2">
              {MEDIOS.map((m) => (
                <button
                  key={m}
                  type="button"
                  aria-pressed={b.pagos[0]?.medio === m}
                  onClick={() => {
                    despachar({ tipo: "pagos", pagos: [{ medio: m, valor: 0 }] });
                  }}
                  className={cn(
                    "h-9 rounded-full px-3.5 text-[13px]",
                    b.pagos[0]?.medio === m
                      ? "bg-[#13254a] text-white dark:bg-white dark:text-[#13254a]"
                      : "border bg-card hover:bg-muted",
                  )}
                >
                  {nombreDelMedio(m)}
                </button>
              ))}
              {!credito && (
                <button
                  type="button"
                  onClick={() => {
                    const primero = b.pagos[0]?.medio ?? "EFECTIVO";
                    const mitad = Math.round(c.porCobrar / 2);
                    despachar({
                      tipo: "pagos",
                      pagos: [
                        { medio: primero, valor: mitad },
                        {
                          medio: primero === "NEQUI" ? "EFECTIVO" : "NEQUI",
                          valor: c.porCobrar - mitad,
                        },
                      ],
                    });
                  }}
                  className="inline-flex h-9 items-center gap-1.5 rounded-full border border-dashed border-[#9db8ec] px-3.5 text-[13px] text-[#2563d9] dark:text-[#8db6fa]"
                >
                  <Plus className="size-3.5" aria-hidden="true" />
                  Repartir en dos medios
                </button>
              )}
            </div>
          )}
        </div>
      )}

      {credito && cliente && (
        <div className="mt-4">
          <Aviso
            tono={
              cliente.cupoDisponible !== null && cliente.cupoDisponible - c.fiado >= 0
                ? "azul"
                : "rojo"
            }
            icono={<CreditCard />}
          >
            {cliente.cupoDisponible === null ? (
              "Este cliente no tiene cupo de crédito asignado."
            ) : cliente.cupoDisponible - c.fiado >= 0 ? (
              <>
                Le quedarán <b>{pesos(cliente.cupoDisponible - c.fiado)}</b> de cupo después de esta
                venta.
              </>
            ) : (
              <>
                La venta supera su cupo en <b>{pesos(c.fiado - cliente.cupoDisponible)}</b>.
              </>
            )}
          </Aviso>
        </div>
      )}

      <label className="mt-4 block">
        <Etiqueta>
          Observaciones <span className="font-normal text-muted-foreground">(opcional)</span>
        </Etiqueta>
        <textarea
          rows={2}
          maxLength={500}
          value={b.observaciones}
          onChange={(e) => {
            despachar({ tipo: "observaciones", texto: e.target.value });
          }}
          placeholder="Por ejemplo: la recoge el sábado"
          className="w-full resize-none rounded-[14px] border bg-card px-3.5 py-3 text-sm outline-none focus:border-primary"
        />
      </label>

      <Resumen cotizacion={cotizacion} cuentas={c} credito={credito} medio={b.pagos[0]?.medio} />
      {cotizacion?.ganancia != null && total > 0 && <Ganancia cotizacion={cotizacion} />}
      <Confirmar {...p} total={total} className="hidden md:block" />
    </Paso>
  );
}

function Etiqueta({ children }: { children: React.ReactNode }) {
  return <p className="mb-2 text-[13px] font-medium">{children}</p>;
}

function CampoPesos({
  etiqueta,
  valor,
  alCambiar,
  oculta,
}: {
  etiqueta: string;
  valor: number;
  alCambiar: (v: number) => void;
  oculta?: boolean;
}) {
  return (
    <label className="block min-w-0 flex-1">
      <span className={oculta ? "sr-only" : "mb-2 block text-[13px] font-medium"}>{etiqueta}</span>
      <span className="flex h-[50px] items-center gap-1 rounded-[14px] border bg-card px-4 text-lg focus-within:border-primary focus-within:ring-4 focus-within:ring-primary/15">
        <span className="text-muted-foreground">$</span>
        <input
          inputMode="numeric"
          value={valor ? valor.toLocaleString("es-CO") : ""}
          placeholder="0"
          onChange={(e) => {
            alCambiar(Number(e.target.value.replace(/\D/g, "").slice(0, 10)));
          }}
          className="min-w-0 flex-1 bg-transparent outline-none"
        />
      </span>
    </label>
  );
}

function Renglon({
  etiqueta,
  valor,
  className,
}: {
  etiqueta: string;
  valor: string;
  className?: string;
}) {
  return (
    <div className={cn("flex items-baseline justify-between gap-3 py-1.5", className)}>
      <dt>{etiqueta}</dt>
      <dd className="whitespace-nowrap">{valor}</dd>
    </div>
  );
}

function Resumen({
  cotizacion: q,
  cuentas: c,
  credito,
  medio,
}: {
  cotizacion: Cotizacion | undefined;
  cuentas: Cuentas;
  credito: boolean;
  medio: MedioPago | undefined;
}) {
  if (!q) return null;
  return (
    <dl aria-live="polite" className="mt-5 rounded-2xl bg-muted px-[18px] py-3.5 text-sm">
      <Renglon
        etiqueta={`Subtotal · ${q.unidades === 1 ? "1 unidad" : `${String(q.unidades)} unidades`}`}
        valor={pesos(q.subtotal)}
        className="text-muted-foreground"
      />
      {Number(q.descuento) > 0 && (
        <Renglon
          etiqueta="Descuentos"
          valor={`−${pesos(q.descuento)}`}
          className="text-[#a25e0b] dark:text-alerta"
        />
      )}
      <Renglon etiqueta="IVA incluido" valor={pesos(q.iva)} className="text-muted-foreground" />
      <Renglon
        etiqueta="Total de la venta"
        valor={pesos(q.total)}
        className="mt-1.5 border-t pt-3 text-lg md:text-[22px]"
      />
      {(c.saldo > 0 || credito) && (
        <div className="mt-2 border-t border-dashed pt-2 text-[13px]">
          {c.saldo > 0 && (
            <Renglon
              etiqueta="Saldo a favor que usa"
              valor={`−${pesos(c.saldo)}`}
              className="text-[#1f7a45] dark:text-exito"
            />
          )}
          {credito ? (
            <>
              {c.pagaHoy > 0 && (
                <Renglon
                  etiqueta={`Abono por ${medio ? nombreDelMedio(medio) : "…"}`}
                  valor={`−${pesos(c.pagaHoy)}`}
                  className="text-muted-foreground"
                />
              )}
              <Renglon
                etiqueta="Queda a crédito"
                valor={pesos(c.fiado)}
                className="text-base font-medium text-[#a25e0b] dark:text-alerta"
              />
            </>
          ) : (
            <Renglon
              etiqueta="Por cobrar hoy"
              valor={pesos(c.porCobrar)}
              className="text-base font-medium"
            />
          )}
        </div>
      )}
    </dl>
  );
}

function Ganancia({ cotizacion: q }: { cotizacion: Cotizacion }) {
  return (
    <div className="relative isolate mt-3 overflow-hidden rounded-[18px] bg-[#0f2347] px-[18px] py-4 text-white">
      <FondoMontana />
      <p className="flex items-center gap-1.5 text-xs text-[#b9c7e2]">
        <Lock className="size-3" aria-hidden="true" />
        Solo lo ve quien tiene permiso de costos
      </p>
      <div className="mt-2.5 flex items-end justify-between gap-3">
        <div>
          <p className="text-xs text-[#b9c7e2]">Ganancia de esta venta</p>
          <p className="mt-1 text-[28px] font-light">{pesos(q.ganancia)}</p>
        </div>
        <span className="rounded-full bg-[#08142c]/55 px-2.5 py-1 text-[13px] text-[#b8f0d4]">
          {porcentaje(q.margen_pct)} de margen
        </span>
      </div>
      <p className="mt-2.5 text-xs text-[#b9c7e2]">
        Costo {pesos(q.costo)} por PEPS: salen primero los lotes más antiguos.
      </p>
    </div>
  );
}

export function Confirmar({
  pendientes,
  enviando,
  alConfirmar,
  total,
  className,
}: Props & { total: number }) {
  const listo = pendientes.length === 0 && !enviando;
  return (
    <div className={className}>
      <button
        type="button"
        disabled={!listo}
        onClick={alConfirmar}
        aria-describedby={pendientes.length ? "falta-para-confirmar" : undefined}
        className="mt-4 flex h-[52px] w-full items-center justify-center gap-2.5 rounded-full bg-[#0e0f11] text-[15px] font-medium text-white transition-opacity hover:opacity-90 disabled:opacity-45 dark:bg-white dark:text-[#0e0f11]"
      >
        <Check className="size-[18px]" aria-hidden="true" />
        {enviando
          ? "Registrando…"
          : total > 0
            ? `Confirmar venta · ${pesos(total)}`
            : "Confirmar venta"}
      </button>
      {pendientes.length > 0 && (
        <p id="falta-para-confirmar" className="mt-2 text-center text-xs text-muted-foreground">
          {pendientes.join(" · ")}
        </p>
      )}
      <div className="mt-2.5 flex justify-between text-xs text-muted-foreground">
        <Link to={HISTORIAL} className="underline-offset-4 hover:underline">
          Cancelar
        </Link>
        <span className="hidden lg:inline">
          <kbd className="rounded-md border bg-card px-1.5 font-sans">Ctrl</kbd> +{" "}
          <kbd className="rounded-md border bg-card px-1.5 font-sans">Enter</kbd> confirma
        </span>
      </div>
    </div>
  );
}
