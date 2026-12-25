import { useState } from "react";

import { useInteligenciaCuposCredito } from "@/api/generado/inteligencia/inteligencia";
import type { PerfilDeRiesgo } from "@/api/generado/modelos";
import { aNumero, pesos } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { Escenario } from "../Controles";
import { PERFIL } from "../textos";
import { Calculando, Fallo } from "./Estados";

export function Cupos() {
  const [perfil, setPerfil] = useState<PerfilDeRiesgo>("MODERADO");
  const r = useInteligenciaCuposCredito({ perfil }, { query: { placeholderData: (p) => p } });
  const d = r.data;
  const sube = d?.filter((c) => aNumero(c.cupo_sugerido) > aNumero(c.cupo_actual)).length ?? 0;
  const baja = d?.filter((c) => aNumero(c.cupo_sugerido) < aNumero(c.cupo_actual)).length ?? 0;
  return (
    <Escenario
      supuestos={
        <>
          <div role="radiogroup" aria-label="Perfil de riesgo" className="grid gap-2">
            <p className="text-[13px] font-medium">Perfil de riesgo</p>
            {PERFIL.map((p) => (
              <button
                key={p.perfil}
                type="button"
                role="radio"
                aria-checked={perfil === p.perfil}
                onClick={() => {
                  setPerfil(p.perfil);
                }}
                className={cn(
                  "flex items-center justify-between rounded-[12px] border px-3.5 py-2.5 text-left text-[13px]",
                  perfil === p.perfil
                    ? "border-[#2e7cf6] bg-[#e8effd] dark:bg-[#2563d9]/20"
                    : "hover:bg-muted",
                )}
              >
                <span className="font-medium">{p.nombre}</span>
                <span className="text-xs text-muted-foreground">{p.detalle}</span>
              </button>
            ))}
          </div>
          <p className="text-xs text-muted-foreground">
            Cupo base: compra mensual del cliente por un factor según su plazo de pago (2 si paga en
            15 días o menos, 0 si tarda más de 60). Un saldo con más de 30 días de mora lleva el
            cupo sugerido a cero.
          </p>
        </>
      }
      resultado={
        d ? (
          d.length === 0 ? (
            <p className="rounded-[14px] bg-muted px-3.5 py-3 text-[13px]">
              Sin clientes con historial de compras.
            </p>
          ) : (
            <>
              <p className="text-[13px] text-muted-foreground">
                {sube} {sube === 1 ? "cupo con margen de aumento" : "cupos con margen de aumento"} ·{" "}
                {baja} {baja === 1 ? "cupo por reducir" : "cupos por reducir"}
              </p>
              <div className="overflow-x-auto rounded-[14px] border">
                <table className="w-full min-w-[620px] text-[13px]">
                  <thead>
                    <tr className="bg-muted text-left text-xs text-muted-foreground [&>th]:px-3 [&>th]:py-2 [&>th]:font-medium [&>th]:whitespace-nowrap">
                      <th scope="col">Cliente</th>
                      <th scope="col" className="text-right">
                        Compra mensual
                      </th>
                      <th scope="col" className="text-right">
                        Saldo
                      </th>
                      <th scope="col" className="text-right">
                        Cupo actual
                      </th>
                      <th scope="col" className="text-right">
                        Cupo sugerido
                      </th>
                    </tr>
                  </thead>
                  <tbody className="[&_td]:border-t [&_td]:px-3 [&_td]:py-2">
                    {d.map((c) => {
                      const dif = aNumero(c.cupo_sugerido) - aNumero(c.cupo_actual);
                      return (
                        <tr key={c.cliente_id}>
                          <td>
                            {c.nombre}
                            <span className="block text-[11px] text-muted-foreground">
                              {c.razon}
                              {c.paga_en_dias !== null &&
                                ` · paga en ${String(c.paga_en_dias)} días`}
                            </span>
                          </td>
                          <td className="text-right whitespace-nowrap">
                            {pesos(c.compra_mensual)}
                          </td>
                          <td
                            className={cn(
                              "text-right whitespace-nowrap",
                              c.en_mora && "text-[#c23030] dark:text-[#f19a9a]",
                            )}
                          >
                            {pesos(c.saldo_actual)}
                          </td>
                          <td className="text-right whitespace-nowrap">{pesos(c.cupo_actual)}</td>
                          <td
                            className={cn(
                              "text-right font-medium whitespace-nowrap",
                              dif > 0 && "text-[#1f7a45] dark:text-[#7fd6a4]",
                              dif < 0 && "text-[#c23030] dark:text-[#f19a9a]",
                            )}
                          >
                            {pesos(c.cupo_sugerido)}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </>
          )
        ) : r.error ? (
          <Fallo error={r.error} />
        ) : (
          <Calculando />
        )
      }
    />
  );
}
