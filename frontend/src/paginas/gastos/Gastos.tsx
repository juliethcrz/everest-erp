import { AlertTriangle, ChevronLeft, ChevronRight, Plus } from "lucide-react";
import { useState } from "react";

import { useGastosResumen } from "@/api/generado/gastos/gastos";
import { useInventarioListarSedes } from "@/api/generado/inventario/inventario";
import type { GastoFijoSalida } from "@/api/generado/modelos";
import { ErrorDeCarga, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { nombreDelMes, pesos } from "@/lib/formato";
import { entre, useParametro } from "@/lib/parametros";
import { cn } from "@/lib/utils";
import { tienePermiso } from "@/sesion/acciones";
import { useSesion } from "@/sesion/useSesion";

import { mesDe } from "../ventas/textos";
import { Cascada } from "./Cascada";
import { Fijos } from "./Fijos";
import { FormularioFijo } from "./FormularioFijo";
import { Historico } from "./Historico";
import { IndicadoresGastos } from "./IndicadoresGastos";
import { Movimientos } from "./Movimientos";
import { PorCategoria } from "./PorCategoria";
import { Presupuesto } from "./Presupuesto";
import { RegistrarGasto } from "./RegistrarGasto";
import { moverMes } from "./textos";

type Vista = "movimientos" | "fijos";
type Dialogo =
  | { tipo: "gasto"; fijo?: GastoFijoSalida }
  | { tipo: "fijo"; fijo?: GastoFijoSalida }
  | { tipo: "presupuesto" };

/** Pantalla 8: cuánto cuesta sostener el negocio y cuánto queda al final del mes. */
export function Gastos() {
  const { usuario } = useSesion();
  const puedeRegistrar = tienePermiso(usuario, "gastos.registrar");
  const hoy = mesDe(new Date());
  const [mes, setMes] = useState(hoy);
  const inicial = entre(useParametro("vista"), ["movimientos", "fijos"] as const, "movimientos");
  const [vista, setVista] = useState<Vista>(inicial);
  const [dialogo, setDialogo] = useState<Dialogo | null>(null);
  const sedes = useInventarioListarSedes({ query: { enabled: puedeRegistrar } });
  const sedeId = usuario?.sede_id ?? sedes.data?.[0]?.id ?? "";
  const resumen = useGastosResumen({ mes }, { query: { placeholderData: (p) => p } });
  const r = resumen.data;
  const nombre = nombreDelMes(`${mes}-01`);
  const cerrar = () => {
    setDialogo(null);
  };

  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-4">
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-[28px] leading-tight font-normal tracking-tight md:text-[34px] xl:text-[40px]">
            Gastos
          </h1>
          <p className="mt-2 text-sm text-muted-foreground md:text-[15px]">
            {r
              ? `Gasto de ${nombre}: ${pesos(r.total)} · utilidad operacional: ${pesos(r.cascada.utilidad)}`
              : "Gastos operacionales, presupuesto y utilidad del mes."}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex h-11 items-center rounded-full border bg-card p-1">
            <button
              type="button"
              aria-label="Mes anterior"
              onClick={() => {
                setMes((m) => moverMes(m, -1));
              }}
              className="inline-flex size-9 items-center justify-center rounded-full hover:bg-muted"
            >
              <ChevronLeft className="size-4" aria-hidden="true" />
            </button>
            <span className="w-32 text-center text-sm capitalize" aria-live="polite">
              {nombre} {mes.slice(0, 4)}
            </span>
            <button
              type="button"
              aria-label="Mes siguiente"
              disabled={mes >= hoy}
              onClick={() => {
                setMes((m) => moverMes(m, 1));
              }}
              className="inline-flex size-9 items-center justify-center rounded-full hover:bg-muted disabled:opacity-30"
            >
              <ChevronRight className="size-4" aria-hidden="true" />
            </button>
          </div>
          {puedeRegistrar && sedeId && (
            <button
              type="button"
              onClick={() => {
                setDialogo({ tipo: "gasto" });
              }}
              className="inline-flex h-11 items-center gap-2 rounded-full bg-[#0e0f11] px-5 text-sm font-medium text-white hover:opacity-90 dark:bg-white dark:text-[#0e0f11]"
            >
              <Plus className="size-4" aria-hidden="true" />
              Registrar gasto
            </button>
          )}
        </div>
      </div>

      {r && r.fijos_pendientes.length > 0 && (
        <div
          role="status"
          className="flex flex-wrap items-center gap-3 rounded-[16px] border border-[#f5dca8] bg-[#fdf3e1] px-4 py-3 text-[13px] text-[#7a4a0a] dark:border-[#a25e0b]/50 dark:bg-[#a25e0b]/15 dark:text-[#f4c983]"
        >
          <AlertTriangle className="size-4 shrink-0" aria-hidden="true" />
          <p className="min-w-0 flex-1">
            Gastos fijos vencidos sin registrar:{" "}
            <span className="font-medium">{r.fijos_pendientes.join(", ")}</span>.
          </p>
          <button
            type="button"
            onClick={() => {
              setVista("fijos");
              document.getElementById("detalle-gastos")?.scrollIntoView({ behavior: "smooth" });
            }}
            className="h-8 rounded-full bg-[#a25e0b] px-3.5 text-xs font-medium text-white hover:opacity-90"
          >
            Ver gastos fijos
          </button>
        </div>
      )}

      {r ? (
        <IndicadoresGastos r={r} />
      ) : resumen.error ? (
        <Tarjeta>
          <ErrorDeCarga error={resumen.error} />
        </Tarjeta>
      ) : (
        <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4" aria-busy="true">
          {Array.from({ length: 4 }, (_, i) => (
            <div key={i} className="h-44 animate-pulse rounded-[20px] bg-card" />
          ))}
        </div>
      )}

      {r && (
        <div className="grid grid-cols-1 gap-3 md:gap-3.5 xl:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] xl:gap-4">
          <Cascada c={r.cascada} mes={nombre} />
          <PorCategoria
            filas={r.por_categoria}
            alPresupuestar={
              puedeRegistrar
                ? () => {
                    setDialogo({ tipo: "presupuesto" });
                  }
                : undefined
            }
          />
        </div>
      )}

      <div id="detalle-gastos" className="scroll-mt-4">
        <Tarjeta
          titulo={vista === "movimientos" ? "Movimientos" : "Gastos fijos"}
          subtitulo={
            vista === "movimientos"
              ? `Cada gasto de ${nombre}`
              : "Pagos mensuales recurrentes y su estado de registro"
          }
        >
          <div
            role="tablist"
            aria-label="Vistas de gastos"
            className="mt-4 flex gap-0.5 self-start rounded-full bg-muted p-1"
          >
            {(
              [
                ["movimientos", "Movimientos"],
                ["fijos", "Gastos fijos"],
              ] as const
            ).map(([clave, texto]) => (
              <button
                key={clave}
                type="button"
                role="tab"
                aria-selected={vista === clave}
                onClick={() => {
                  setVista(clave);
                }}
                className={cn(
                  "flex h-9 items-center gap-1.5 rounded-full px-4 text-[13px] whitespace-nowrap text-muted-foreground",
                  vista === clave && "bg-card font-medium text-foreground shadow-1",
                )}
              >
                {texto}
                {clave === "fijos" && r && r.fijos_pendientes.length > 0 && (
                  <span className="rounded-full bg-[#e0524f] px-1.5 text-[11px] text-white">
                    {r.fijos_pendientes.length}
                  </span>
                )}
              </button>
            ))}
          </div>
          <div role="tabpanel">
            {vista === "movimientos" ? (
              <Movimientos mes={mes} puedeAnular={puedeRegistrar} />
            ) : (
              <Fijos
                mes={mes}
                esMesActual={mes === hoy}
                {...(puedeRegistrar && {
                  alCrear: () => {
                    setDialogo({ tipo: "fijo" });
                  },
                  alEditar: (fijo: GastoFijoSalida) => {
                    setDialogo({ tipo: "fijo", fijo });
                  },
                  ...(sedeId && {
                    alRegistrar: (fijo: GastoFijoSalida) => {
                      setDialogo({ tipo: "gasto", fijo });
                    },
                  }),
                })}
              />
            )}
          </div>
        </Tarjeta>
      </div>

      <Historico anio={Number(mes.slice(0, 4))} />

      {dialogo?.tipo === "gasto" && sedeId && (
        <RegistrarGasto sedeId={sedeId} fijo={dialogo.fijo} alCerrar={cerrar} />
      )}
      {dialogo?.tipo === "fijo" && <FormularioFijo fijo={dialogo.fijo} alCerrar={cerrar} />}
      {dialogo?.tipo === "presupuesto" && r && (
        <Presupuesto mes={mes} actual={r.por_categoria} alCerrar={cerrar} />
      )}
    </div>
  );
}
