import { Wallet } from "lucide-react";

import type { Cascada as Datos } from "@/api/generado/modelos";
import { FondoMontana } from "@/componentes/tarjetas/FondoMontana";
import { aNumero, pesos, porcentaje } from "@/lib/formato";
import { cn } from "@/lib/utils";

interface Paso {
  nombre: string;
  valor: number;
  signo: "" | "−" | "=";
  detalle?: string;
}

/** Estado de resultados del mes: el estado de resultados del mes en cinco renglones (RF-090). */
export function Cascada({ c, mes, className }: { c: Datos; mes: string; className?: string }) {
  const ventas = aNumero(c.ventas);
  const iva = aNumero(c.iva);
  const utilidad = aNumero(c.utilidad);
  const fiado = aNumero(c.credito_pendiente);
  const pasos: Paso[] = [
    {
      nombre: "Ventas",
      valor: ventas,
      signo: "",
      detalle: `${String(c.numero_ventas)} ventas · ${String(c.clientes)} clientes`,
    },
    ...(iva ? [{ nombre: "IVA", valor: iva, signo: "−" as const }] : []),
    { nombre: "Costo de la mercancía vendida", valor: aNumero(c.costo_mercancia), signo: "−" },
    {
      nombre: "Utilidad bruta",
      valor: aNumero(c.ganancia_bruta),
      signo: "=",
      detalle: `margen ${porcentaje(c.margen_bruto_pct, 1)}`,
    },
    { nombre: "Gastos operacionales", valor: aNumero(c.gastos), signo: "−" },
  ];
  return (
    <section
      className={cn(
        "relative isolate flex min-w-0 flex-col overflow-hidden rounded-[20px] bg-[#0f2347] p-5 text-white shadow-[0_18px_40px_-22px_rgb(15_35_71/0.9)] md:p-[22px]",
        className,
      )}
    >
      <FondoMontana oscura />
      <div className="flex items-center justify-between gap-2">
        <p className="flex items-center gap-2 text-[13px] font-medium">
          <Wallet className="size-4 text-white/80" aria-hidden="true" />
          Estado de resultados del mes
        </p>
        <span className="rounded-full bg-white/10 px-3 py-1.5 text-xs capitalize">{mes}</span>
      </div>
      <dl className="mt-4 flex flex-col text-[13px]">
        {pasos.map((p) => (
          <div
            key={p.nombre}
            className={cn(
              "flex items-baseline gap-3 py-2",
              p.signo === "=" ? "border-t border-white/25" : "border-t border-white/10",
            )}
          >
            <dt className="min-w-0 flex-1">
              <span className="mr-1.5 inline-block w-3 text-white/60">{p.signo}</span>
              <span className={p.signo === "=" ? "font-medium" : "text-white/85"}>{p.nombre}</span>
              {p.detalle && <span className="ml-2 text-[11px] text-white/60">{p.detalle}</span>}
            </dt>
            <dd className={cn("whitespace-nowrap", p.signo === "=" && "font-medium")}>
              {p.signo === "−" ? `−${pesos(p.valor)}` : pesos(p.valor)}
            </dd>
          </div>
        ))}
      </dl>
      <div className="mt-auto rounded-[16px] bg-white/10 p-4 backdrop-blur-sm">
        <p className="text-xs text-white/75">Utilidad operacional</p>
        <p className="mt-1 flex flex-wrap items-baseline gap-x-3">
          <span className={cn("text-[32px] leading-none", utilidad < 0 && "text-[#ffb4b0]")}>
            {pesos(utilidad)}
          </span>
          <span className="text-xs text-white/75">
            margen neto {porcentaje(c.margen_neto_pct, 1)}
          </span>
        </p>
        {fiado > 0 && (
          <p className="mt-2.5 text-[11px] leading-snug text-white/70">
            {pesos(fiado)} corresponde a ventas a crédito: se reconoce como utilidad pero aún no ha
            ingresado a caja.
          </p>
        )}
      </div>
    </section>
  );
}
