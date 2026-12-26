import { useMutation, useQueryClient } from "@tanstack/react-query";
import { RotateCcw } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import { bitacoraRevertir } from "@/api/generado/bitacora/bitacora";
import type { FormaReintegro, RegistroBitacora } from "@/api/generado/modelos";
import { BOTON_PRIMARIO, BOTON_SECUNDARIO, Ventana } from "@/componentes/ui/Ventana";
import { cn } from "@/lib/utils";

import { TONO, accion, cambios, nombreEntidad } from "./textos";

/** El detalle de un registro: qué cambió, desde dónde y, si aplica, la reversión. */
export function DetalleRegistro({
  registro: r,
  alCerrar,
}: {
  registro: RegistroBitacora;
  alCerrar: () => void;
}) {
  const [revirtiendo, setRevirtiendo] = useState(false);
  const [motivo, setMotivo] = useState("");
  const [reintegro, setReintegro] = useState<FormaReintegro>("SALDO_A_FAVOR");
  const a = accion(r.accion);
  const diferencias = cambios(r.antes, r.despues);
  const consultas = useQueryClient();
  const revertir = useMutation({
    mutationFn: () => bitacoraRevertir(r.id, { motivo: motivo.trim(), forma_reintegro: reintegro }),
    onSuccess: (res) => {
      toast.success(res.resultado);
      void consultas.invalidateQueries();
      alCerrar();
    },
    onError: (e) => {
      toast.error(e instanceof ErrorApi ? e.message : "No fue posible revertir la acción");
    },
  });
  const rev = r.reversion;

  return (
    <Ventana
      titulo={r.descripcion}
      descripcion={`${new Date(r.fecha).toLocaleString("es-CO", { dateStyle: "long", timeStyle: "medium" })} · ${r.usuario}`}
      ancho="lg"
      alCerrar={alCerrar}
      pie={
        rev ? (
          revirtiendo ? (
            <>
              <button
                type="button"
                onClick={() => {
                  setRevirtiendo(false);
                }}
                className={BOTON_SECUNDARIO}
              >
                Cancelar
              </button>
              <button
                type="button"
                disabled={motivo.trim().length < 5 || revertir.isPending}
                onClick={() => {
                  revertir.mutate();
                }}
                className={cn(BOTON_PRIMARIO, "bg-[#c23030] dark:bg-[#c23030] dark:text-white")}
              >
                Confirmar: {rev.etiqueta.toLowerCase()}
              </button>
            </>
          ) : (
            <button
              type="button"
              disabled={!rev.disponible}
              title={rev.motivo_no_disponible ?? undefined}
              onClick={() => {
                setRevirtiendo(true);
              }}
              className={BOTON_SECUNDARIO}
            >
              <RotateCcw className="size-4" aria-hidden="true" />
              {rev.etiqueta}
            </button>
          )
        ) : undefined
      }
    >
      <div className="flex flex-col gap-4">
        <dl className="grid grid-cols-2 gap-2 text-[13px] sm:grid-cols-4">
          {[
            ["Módulo", nombreEntidad(r.entidad)],
            ["Acción", a.nombre],
            ["Identificador", r.entidad_id.slice(0, 8)],
            ["Dirección IP", r.ip ?? "—"],
          ].map(([t, v]) => (
            <div key={t} className="rounded-[12px] bg-muted px-3 py-2">
              <dt className="text-[11px] text-muted-foreground">{t}</dt>
              <dd className="mt-0.5 truncate font-medium">{v}</dd>
            </div>
          ))}
        </dl>

        {diferencias.length > 0 ? (
          <div className="overflow-x-auto rounded-[12px] border">
            <table className="w-full text-[12px]">
              <thead>
                <tr className="bg-muted text-left text-muted-foreground [&>th]:px-3 [&>th]:py-2 [&>th]:font-medium">
                  <th scope="col">Campo</th>
                  <th scope="col">Antes</th>
                  <th scope="col">Después</th>
                </tr>
              </thead>
              <tbody className="[&_td]:border-t [&_td]:px-3 [&_td]:py-2 [&_td]:align-top">
                {diferencias.map((d) => (
                  <tr key={d.campo}>
                    <td className="font-medium first-letter:uppercase">{d.campo}</td>
                    <td className="max-w-[260px] break-words text-[#c23030] dark:text-[#f19a9a]">
                      {d.antes}
                    </td>
                    <td className="max-w-[260px] break-words text-[#1f7a45] dark:text-[#7fd6a4]">
                      {d.despues}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className={cn("rounded-[12px] px-3 py-2 text-xs", TONO.gris)}>
            Esta acción no registra cambios de campos.
          </p>
        )}

        {rev && !rev.disponible && rev.motivo_no_disponible && (
          <p className="text-xs text-muted-foreground">
            No se puede revertir: {rev.motivo_no_disponible}
          </p>
        )}

        {revirtiendo && rev && (
          <div className="flex flex-col gap-3 rounded-[16px] border border-[#f5dca8] bg-[#fdf3e1] p-4 text-[#7a4a0a] dark:border-[#a25e0b]/50 dark:bg-[#a25e0b]/15 dark:text-[#f4c983]">
            <p className="text-[13px] font-medium">
              {rev.etiqueta}: la reversión queda registrada en la bitácora con su motivo.
            </p>
            {r.entidad === "Venta" && (
              <fieldset className="flex flex-wrap gap-2 text-xs">
                <legend className="mb-1.5 font-medium">Lo que el cliente ya pagó</legend>
                {(
                  [
                    ["SALDO_A_FAVOR", "Queda como saldo a favor"],
                    ["REEMBOLSO", "Se le reembolsa"],
                  ] as const
                ).map(([valor, texto]) => (
                  <label key={valor} className="flex items-center gap-1.5">
                    <input
                      type="radio"
                      name="reintegro"
                      checked={reintegro === valor}
                      onChange={() => {
                        setReintegro(valor);
                      }}
                    />
                    {texto}
                  </label>
                ))}
              </fieldset>
            )}
            <label className="grid gap-1 text-xs font-medium">
              Motivo
              <textarea
                value={motivo}
                maxLength={300}
                rows={2}
                onChange={(e) => {
                  setMotivo(e.target.value);
                }}
                className="resize-none rounded-lg border bg-card px-3 py-2 text-sm font-normal text-foreground outline-none focus:border-primary"
              />
            </label>
          </div>
        )}
      </div>
    </Ventana>
  );
}
