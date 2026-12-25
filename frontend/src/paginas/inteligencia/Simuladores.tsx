import {
  Banknote,
  Calculator,
  CreditCard,
  PackageX,
  Scale,
  Target,
  Truck,
  UserRoundCheck,
  type LucideIcon,
} from "lucide-react";
import { useState } from "react";

import { useInteligenciaPuntoDePartida } from "@/api/generado/inteligencia/inteligencia";
import { Cargando, ErrorDeCarga, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { mesCorto, pesos, porcentaje } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { Costos } from "./simuladores/Costos";
import { Cupos } from "./simuladores/Cupos";
import { Financiacion } from "./simuladores/Financiacion";
import { Meta } from "./simuladores/Meta";
import { Proveedor } from "./simuladores/Proveedor";
import { Quiebre } from "./simuladores/Quiebre";
import { Reactivacion } from "./simuladores/Reactivacion";
import { Retiro } from "./simuladores/Retiro";
import { type ClaveSimulador, SIMULADORES } from "./textos";

const ICONOS: Record<ClaveSimulador, LucideIcon> = {
  meta: Target,
  reactivacion: UserRoundCheck,
  proveedor: Truck,
  quiebre: PackageX,
  cupos: CreditCard,
  retiro: Banknote,
  costos: Scale,
  financiacion: Calculator,
};

/** Lista de simuladores a la izquierda y el escenario elegido a la derecha (opción B). */
export function Simuladores({ inicial }: { inicial: ClaveSimulador }) {
  const [activo, setActivo] = useState<ClaveSimulador>(inicial);
  const base = useInteligenciaPuntoDePartida();
  const actual = SIMULADORES.find((s) => s.clave === activo) ?? SIMULADORES[0];
  const b = base.data;

  return (
    <div className="grid gap-3 md:gap-3.5 lg:grid-cols-[300px_minmax(0,1fr)] xl:gap-4">
      <nav
        aria-label="Simuladores"
        className="hidden flex-col gap-1 rounded-[20px] tarjeta bg-card p-2.5 lg:flex"
      >
        {SIMULADORES.map((s) => {
          const Icono = ICONOS[s.clave];
          const elegido = s.clave === activo;
          return (
            <button
              key={s.clave}
              type="button"
              aria-current={elegido ? "true" : undefined}
              onClick={() => {
                setActivo(s.clave);
              }}
              className={cn(
                "flex items-start gap-3 rounded-[14px] px-3 py-2.5 text-left transition-colors",
                elegido ? "bg-[#0f2347] text-white" : "hover:bg-muted",
              )}
            >
              <span
                aria-hidden="true"
                className={cn(
                  "mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-[10px]",
                  elegido ? "bg-white/15" : "bg-muted",
                )}
              >
                <Icono className="size-4" />
              </span>
              <span className="min-w-0">
                <span className="block text-[13px] leading-snug font-medium">{s.nombre}</span>
                <span
                  className={cn(
                    "mt-0.5 block text-[11px] leading-snug",
                    elegido ? "text-white/70" : "text-muted-foreground",
                  )}
                >
                  {s.detalle}
                </span>
              </span>
            </button>
          );
        })}
      </nav>

      <Tarjeta
        titulo={actual?.nombre}
        subtitulo={actual?.detalle}
        accion={
          <label className="lg:hidden">
            <span className="sr-only">Simulador</span>
            <select
              value={activo}
              onChange={(e) => {
                setActivo(e.target.value as ClaveSimulador);
              }}
              className="h-9 max-w-[180px] rounded-full border bg-card px-3 text-xs outline-none"
            >
              {SIMULADORES.map((s) => (
                <option key={s.clave} value={s.clave}>
                  {s.nombre}
                </option>
              ))}
            </select>
          </label>
        }
      >
        {base.isPending ? (
          <Cargando />
        ) : !b ? (
          <ErrorDeCarga error={base.error} />
        ) : (
          <>
            <p className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-muted-foreground">
              <span>
                Base: {mesCorto(b.ultimo_mes)} {b.ultimo_mes.slice(0, 4)}
              </span>
              <span>Ventas {pesos(b.vendido_ultimo_mes)}</span>
              <span>Margen bruto {porcentaje(b.margen_bruto_pct, 1)}</span>
              <span>Ticket {pesos(b.ticket_promedio)}</span>
            </p>
            {!b.suficiente && (
              <p className="mt-3 rounded-[14px] bg-[#fdf3e1] px-3.5 py-2.5 text-xs text-[#7a4a0a] dark:bg-[#a25e0b]/15 dark:text-[#f4c983]">
                Historial de ventas insuficiente: los resultados son indicativos hasta completar al
                menos un mes cerrado de operación.
              </p>
            )}
            {activo === "meta" && <Meta base={b} />}
            {activo === "reactivacion" && <Reactivacion base={b} />}
            {activo === "proveedor" && <Proveedor base={b} />}
            {activo === "quiebre" && <Quiebre />}
            {activo === "cupos" && <Cupos />}
            {activo === "retiro" && <Retiro base={b} />}
            {activo === "costos" && <Costos />}
            {activo === "financiacion" && <Financiacion />}
          </>
        )}
      </Tarjeta>
    </div>
  );
}
