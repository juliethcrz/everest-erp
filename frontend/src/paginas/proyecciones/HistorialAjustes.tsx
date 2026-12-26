import { Dialog } from "radix-ui";

import { useProyeccionesHistorialAjustes } from "@/api/generado/proyecciones/proyecciones";
import { Cargando, ErrorDeCarga, SinDatos } from "@/componentes/tarjetas/Tarjeta";
import { cn } from "@/lib/utils";

import { IMPULSOR } from "./textos";

const fecha = (f: string) =>
  new Date(f).toLocaleDateString("es-CO", { day: "numeric", month: "short", year: "numeric" });

/** Cada ajuste de impulsor, vigente o retirado: nada se borra. */
export function HistorialAjustes({ alCerrar }: { alCerrar: () => void }) {
  const historial = useProyeccionesHistorialAjustes();
  return (
    <Dialog.Root
      open
      onOpenChange={(a) => {
        if (!a) alCerrar();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-foreground/40" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 flex max-h-[85vh] w-[min(94vw,560px)] -translate-x-1/2 -translate-y-1/2 flex-col rounded-[20px] bg-card p-6 shadow-3">
          <Dialog.Title className="text-lg font-medium">Historial de ajustes</Dialog.Title>
          <Dialog.Description className="mt-1 text-sm text-muted-foreground">
            Supuestos fijados por la administración, con su justificación y vigencia.
          </Dialog.Description>
          <div className="-mx-1 mt-4 min-h-0 flex-1 overflow-y-auto px-1">
            {historial.isPending ? (
              <Cargando />
            ) : !historial.data ? (
              <ErrorDeCarga error={historial.error} />
            ) : historial.data.length === 0 ? (
              <SinDatos>Sin ajustes registrados: todos los impulsores son calculados.</SinDatos>
            ) : (
              <ul className="flex flex-col">
                {historial.data.map((h) => {
                  const d = IMPULSOR[h.impulsor];
                  return (
                    <li key={`${h.impulsor}-${h.creado_en}`} className="border-t py-3 text-[13px]">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-medium">
                          {d.nombre}: {d.formato(h.valor)}
                        </span>
                        <span
                          className={cn(
                            "rounded-full px-2 py-0.5 text-[11px] font-medium",
                            h.retirado_en
                              ? "bg-muted text-muted-foreground"
                              : "bg-[#e6f5ec] text-[#1f7a45] dark:bg-[#1f7a45]/25 dark:text-[#7fd6a4]",
                          )}
                        >
                          {h.retirado_en ? "Retirado" : "Vigente"}
                        </span>
                      </div>
                      <p className="mt-1 text-muted-foreground">«{h.justificacion}»</p>
                      <p className="mt-1 text-[11px] text-muted-foreground">
                        {h.creado_por} · {fecha(h.creado_en)}
                        {h.retirado_en &&
                          ` · retirado el ${fecha(h.retirado_en)}${h.retirado_por ? ` por ${h.retirado_por}` : ""}`}
                      </p>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
