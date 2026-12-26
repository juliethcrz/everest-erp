import { FileSpreadsheet, FileText, X } from "lucide-react";
import { Dialog } from "radix-ui";
import { useState } from "react";

import type { HojaVista, InformeDisponible } from "@/api/generado/modelos";
import { useReportesVistaPrevia } from "@/api/generado/reportes/reportes";
import { Cargando, ErrorDeCarga, SinDatos } from "@/componentes/tarjetas/Tarjeta";
import { cn } from "@/lib/utils";

import { useDescargar } from "./descargas";
import { alaDerecha, celda } from "./textos";

function Tabla({ hoja }: { hoja: HojaVista }) {
  if (hoja.total_filas === 0) return <SinDatos>Sin registros en el período.</SinDatos>;
  return (
    <>
      <div className="overflow-x-auto rounded-[12px] border">
        <table className="w-full border-separate border-spacing-0 text-[12px]">
          <thead className="sticky top-0">
            <tr className="bg-muted text-muted-foreground [&>th]:px-3 [&>th]:py-2 [&>th]:font-medium [&>th]:whitespace-nowrap">
              {hoja.columnas.map((c) => (
                <th
                  key={c.nombre}
                  scope="col"
                  className={cn(alaDerecha(c.tipo) ? "text-right" : "text-left")}
                >
                  {c.nombre}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="[&_td]:border-t [&_td]:px-3 [&_td]:py-1.5">
            {hoja.filas.map((fila, i) => (
              <tr key={i}>
                {fila.map((v, j) => {
                  const tipo = hoja.columnas[j]?.tipo ?? "TEXTO";
                  return (
                    <td
                      key={j}
                      className={cn(
                        alaDerecha(tipo)
                          ? "text-right whitespace-nowrap"
                          : "max-w-[260px] truncate",
                      )}
                      title={v ?? undefined}
                    >
                      {celda(v, tipo)}
                    </td>
                  );
                })}
              </tr>
            ))}
            {hoja.totales && (
              <tr className="font-medium [&>td]:border-t-2 [&>td]:bg-muted/50">
                {hoja.totales.map((v, j) => {
                  const c = hoja.columnas[j];
                  return (
                    <td
                      key={j}
                      className={cn(c && alaDerecha(c.tipo) && "text-right whitespace-nowrap")}
                    >
                      {j === 0 ? "Total" : v === null ? "" : celda(v, c?.tipo ?? "PESOS")}
                    </td>
                  );
                })}
              </tr>
            )}
          </tbody>
        </table>
      </div>
      {hoja.total_filas > hoja.filas.length && (
        <p className="mt-2 text-[11px] text-muted-foreground">
          Se muestran {hoja.filas.length} de {hoja.total_filas} filas. El total incluye todas; el
          archivo trae el detalle completo.
        </p>
      )}
    </>
  );
}

/** El informe en pantalla, tal como saldrá en el archivo, antes de descargarlo. */
export function VistaPrevia({
  informe,
  mes,
  alCerrar,
}: {
  informe: InformeDisponible;
  mes: string;
  alCerrar: () => void;
}) {
  const consulta = useReportesVistaPrevia(informe.codigo, { mes });
  const descargar = useDescargar(mes);
  const [hoja, setHoja] = useState(0);
  const v = consulta.data;
  const actual = v?.hojas[hoja];

  return (
    <Dialog.Root
      open
      onOpenChange={(a) => {
        if (!a) alCerrar();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-foreground/40" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 flex max-h-[92vh] w-[min(96vw,980px)] -translate-x-1/2 -translate-y-1/2 flex-col overflow-hidden rounded-[20px] bg-card shadow-3">
          <header className="relative bg-[#0f2347] px-5 py-5 text-white md:px-7">
            <p className="text-[11px] tracking-wide text-white/70 uppercase">
              Vista previa{v ? ` · ${v.codigo}` : ""}
            </p>
            <Dialog.Title className="mt-1 text-xl font-medium">{informe.nombre}</Dialog.Title>
            <Dialog.Description className="mt-1 text-[13px] text-white/80">
              {v?.periodo ?? informe.descripcion}
            </Dialog.Description>
            <Dialog.Close
              aria-label="Cerrar"
              className="absolute top-4 right-4 inline-flex size-9 items-center justify-center rounded-full bg-white/10 hover:bg-white/20"
            >
              <X className="size-4" aria-hidden="true" />
            </Dialog.Close>
          </header>
          <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4 md:px-7">
            {consulta.isPending ? (
              <Cargando />
            ) : !v ? (
              <ErrorDeCarga error={consulta.error} />
            ) : (
              <div className="flex flex-col gap-4">
                {v.resumen.length > 0 && (
                  <dl className="grid grid-cols-1 gap-x-6 sm:grid-cols-2">
                    {v.resumen.map((l) => (
                      <div
                        key={l.concepto}
                        className="flex justify-between gap-3 border-b py-2 text-[13px]"
                      >
                        <dt className="text-muted-foreground">{l.concepto}</dt>
                        <dd className="font-medium whitespace-nowrap">{celda(l.valor, l.tipo)}</dd>
                      </div>
                    ))}
                  </dl>
                )}
                {v.hojas.length > 1 && (
                  <div
                    role="tablist"
                    className="flex gap-0.5 self-start overflow-x-auto rounded-full bg-muted p-1 max-md:max-w-full"
                  >
                    {v.hojas.map((h, i) => (
                      <button
                        key={h.titulo}
                        type="button"
                        role="tab"
                        aria-selected={hoja === i}
                        onClick={() => {
                          setHoja(i);
                        }}
                        className={cn(
                          "h-8 shrink-0 rounded-full px-3.5 text-xs whitespace-nowrap text-muted-foreground",
                          hoja === i && "bg-card font-medium text-foreground shadow-1",
                        )}
                      >
                        {h.titulo}
                      </button>
                    ))}
                  </div>
                )}
                {actual && (
                  <div>
                    {v.hojas.length === 1 && (
                      <p className="mb-2 text-[13px] font-medium">{actual.titulo}</p>
                    )}
                    <Tabla hoja={actual} />
                  </div>
                )}
                {v.nota && <p className="text-[11px] text-muted-foreground">{v.nota}</p>}
              </div>
            )}
          </div>
          <footer className="flex flex-wrap justify-end gap-2 border-t px-5 py-4 md:px-7">
            <button
              type="button"
              onClick={() => {
                descargar(informe, "EXCEL");
              }}
              className="inline-flex h-10 items-center gap-2 rounded-full border bg-card px-4 text-sm hover:bg-muted"
            >
              <FileSpreadsheet className="size-4" aria-hidden="true" />
              Descargar Excel
            </button>
            <button
              type="button"
              onClick={() => {
                descargar(informe, "PDF");
              }}
              className="inline-flex h-10 items-center gap-2 rounded-full bg-[#0e0f11] px-4 text-sm font-medium text-white hover:opacity-90 dark:bg-white dark:text-[#0e0f11]"
            >
              <FileText className="size-4" aria-hidden="true" />
              Descargar PDF
            </button>
          </footer>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
