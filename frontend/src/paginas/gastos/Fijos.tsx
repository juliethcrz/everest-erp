import { CalendarPlus, Pencil } from "lucide-react";

import { useGastosFijos } from "@/api/generado/gastos/gastos";
import type { GastoFijoSalida } from "@/api/generado/modelos";
import { Cargando, ErrorDeCarga, SinDatos } from "@/componentes/tarjetas/Tarjeta";
import { aNumero, pesos } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { nombreDelMedio } from "../ventas/textos";
import { CHIP_FIJO, estadoDelFijo } from "./textos";

interface Props {
  mes: string;
  esMesActual: boolean;
  alRegistrar?: (f: GastoFijoSalida) => void;
  alEditar?: (f: GastoFijoSalida) => void;
  alCrear?: () => void;
}

/** Lo que se paga cada mes y si ya quedó registrado (RF-079). */
export function Fijos({ mes, esMesActual, alRegistrar, alEditar, alCrear }: Props) {
  const fijos = useGastosFijos({ mes });
  const lista = fijos.data ?? [];
  const activos = lista.filter((f) => f.activo);
  const total = activos.reduce((a, f) => a + aNumero(f.valor), 0);
  const hechos = activos.filter((f) => f.registrado_en_el_mes).length;

  if (fijos.isPending) return <Cargando />;
  if (fijos.error) return <ErrorDeCarga error={fijos.error} />;
  return (
    <div className="mt-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-[13px] text-muted-foreground">
          {activos.length
            ? `${String(hechos)} de ${String(activos.length)} registrados · ${pesos(total)} al mes`
            : "Sin gastos fijos registrados."}
        </p>
        {alCrear && (
          <button
            type="button"
            onClick={alCrear}
            className="inline-flex h-9 items-center gap-1.5 rounded-full border bg-card px-3.5 text-[13px] hover:bg-muted"
          >
            <CalendarPlus className="size-3.5" aria-hidden="true" />
            Nuevo gasto fijo
          </button>
        )}
      </div>
      {lista.length === 0 ? (
        <SinDatos>
          Registre el arriendo, los servicios y demás pagos mensuales recurrentes.
        </SinDatos>
      ) : (
        <ul className="mt-3 grid gap-2.5 md:grid-cols-2">
          {lista.map((f) => {
            const estado = estadoDelFijo(f);
            const puedeRegistrar =
              alRegistrar && esMesActual && (estado === "pendiente" || estado === "proximo");
            return (
              <li
                key={f.id}
                className={cn(
                  "flex items-center gap-3.5 rounded-[16px] border p-3.5",
                  estado === "pendiente" && "border-[#f3c5c5] dark:border-[#c23030]/50",
                  estado === "inactivo" && "opacity-60",
                )}
              >
                <span
                  aria-hidden="true"
                  className="flex size-11 shrink-0 flex-col items-center justify-center rounded-[12px] bg-muted leading-none"
                >
                  <span className="text-[9px] text-muted-foreground uppercase">día</span>
                  <span className="mt-0.5 text-base font-medium">{f.dia_del_mes}</span>
                </span>
                <div className="min-w-0 flex-1">
                  <p className="flex items-center gap-2">
                    <span className="truncate text-sm font-medium">{f.descripcion}</span>
                    <span
                      className={cn(
                        "shrink-0 rounded-full px-2 py-0.5 text-[11px] font-medium",
                        CHIP_FIJO[estado].chip,
                      )}
                    >
                      {CHIP_FIJO[estado].nombre}
                    </span>
                  </p>
                  <p className="mt-0.5 truncate text-xs text-muted-foreground">
                    {[f.categoria, f.beneficiario, nombreDelMedio(f.medio_pago)]
                      .filter(Boolean)
                      .join(" · ")}
                  </p>
                </div>
                <div className="flex shrink-0 flex-col items-end gap-1.5">
                  <span className="text-sm whitespace-nowrap">{pesos(f.valor)}</span>
                  <div className="flex gap-1">
                    {alEditar && (
                      <button
                        type="button"
                        aria-label={`Editar ${f.descripcion}`}
                        onClick={() => {
                          alEditar(f);
                        }}
                        className="inline-flex size-7 items-center justify-center rounded-full bg-muted hover:bg-secondary"
                      >
                        <Pencil className="size-3.5" aria-hidden="true" />
                      </button>
                    )}
                    {puedeRegistrar && (
                      <button
                        type="button"
                        onClick={() => {
                          alRegistrar(f);
                        }}
                        className={cn(
                          "h-7 rounded-full px-3 text-xs font-medium",
                          estado === "pendiente"
                            ? "bg-[#0e0f11] text-white dark:bg-white dark:text-[#0e0f11]"
                            : "border bg-card hover:bg-muted",
                        )}
                      >
                        Registrar
                      </button>
                    )}
                  </div>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
