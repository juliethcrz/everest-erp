import { useQueryClient } from "@tanstack/react-query";
import { FileText, RotateCcw, Trash2 } from "lucide-react";
import { Dialog } from "radix-ui";
import { useMemo, useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import { useCarteraEliminarRecibo } from "@/api/generado/cartera/cartera";
import { getDocumentosReciboUrl } from "@/api/generado/documentos/documentos";
import type { PanoramaCartera, ReciboResumen } from "@/api/generado/modelos";
import { Grafica, type OpcionesGrafica } from "@/componentes/graficas/Grafica";
import { Cuerpo, Mosaicos, SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { abrirArchivo } from "@/lib/archivos";
import { aNumero, pesos, pesosCortos, porcentaje } from "@/lib/formato";
import { paleta } from "@/lib/paleta";
import { useTema } from "@/lib/tema";
import { cn } from "@/lib/utils";

import { nombreDelMedio } from "../ventas/textos";
import { TRAMOS, fechaCorta } from "./textos";

type P = { panorama: PanoramaCartera; className?: string };

/** Cuánto de lo que se debe está al día y cuánto lleva vencido, por tramos de 30 días. */
export function Antiguedad({ panorama, className }: P) {
  const total = aNumero(panorama.total);
  return (
    <Tarjeta
      titulo="Antigüedad de la cartera"
      subtitulo="Saldos por tramo de mora"
      className={className}
    >
      {total === 0 ? (
        <SinDatos>Sin cuentas pendientes.</SinDatos>
      ) : (
        <Cuerpo>
          <div
            role="img"
            aria-label={panorama.antiguedad
              .map((t) => `${TRAMOS[t.tramo].nombre} ${pesos(t.valor)}`)
              .join(", ")}
            className="flex h-3.5 gap-[3px] overflow-hidden rounded-full"
          >
            {panorama.antiguedad
              .filter((t) => aNumero(t.valor) > 0)
              .map((t) => (
                <span
                  key={t.tramo}
                  style={{
                    width: `${String((aNumero(t.valor) / total) * 100)}%`,
                    background: TRAMOS[t.tramo].color,
                  }}
                />
              ))}
          </div>
          <ul className="text-[13px]">
            {panorama.antiguedad.map((t) => (
              <li key={t.tramo} className="flex items-center gap-2.5 border-t py-2.5">
                <span
                  aria-hidden="true"
                  className="size-2.5 shrink-0 rounded-[3px]"
                  style={{ background: TRAMOS[t.tramo].color }}
                />
                <span className="flex-1">{TRAMOS[t.tramo].nombre}</span>
                <span className="text-muted-foreground">
                  {t.cuentas === 1 ? "1 cuenta" : `${String(t.cuentas)} cuentas`}
                </span>
                <span className="w-24 text-right">{pesos(t.valor)}</span>
                <span className="w-11 text-right font-medium">
                  {porcentaje((aNumero(t.valor) / total) * 100, 0)}
                </span>
              </li>
            ))}
          </ul>
        </Cuerpo>
      )}
    </Tarjeta>
  );
}

export function Recaudo({ panorama, className }: P) {
  const p = paleta(useTema());
  const dias = panorama.recaudo_por_dia;
  const valores = dias.map((d) => aNumero(d.total));
  const opciones = useMemo<OpcionesGrafica>(() => {
    const ejes = { color: p.texto, fontSize: 11, fontFamily: "Inter Variable, sans-serif" };
    return {
      grid: { left: 48, right: 8, top: 16, bottom: 24 },
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        valueFormatter: (v: number) => pesos(v),
      },
      xAxis: {
        type: "category",
        data: dias.map((d) => String(Number(d.dia.slice(8, 10)))),
        axisTick: { show: false },
        axisLine: { lineStyle: { color: p.reticula } },
        axisLabel: { ...ejes, interval: 4 },
      },
      yAxis: {
        type: "value",
        splitNumber: 3,
        axisLabel: { ...ejes, formatter: pesosCortos },
        splitLine: { lineStyle: { color: p.reticula } },
      },
      series: [
        {
          type: "bar",
          barMaxWidth: 14,
          data: valores.map((v) => ({
            value: v,
            itemStyle: { color: p.verde, borderRadius: [4, 4, 0, 0] },
          })),
        },
      ],
    };
  }, [dias, valores, p]);
  const total = valores.reduce((a, b) => a + b, 0);
  const conAbonos = valores.filter((v) => v > 0).length;
  const mejor = Math.max(...valores, 0);
  return (
    <Tarjeta
      titulo="Recaudo de los últimos 30 días"
      subtitulo="Abonos recibidos por día"
      className={className}
    >
      {total === 0 ? (
        <SinDatos>Sin abonos en los últimos 30 días.</SinDatos>
      ) : (
        <Cuerpo>
          <Grafica
            opciones={opciones}
            etiqueta="Abonos recibidos cada día de los últimos 30 días"
            className="min-h-48 flex-1"
          />
          <Mosaicos
            items={[
              { titulo: "Total", valor: pesosCortos(total), tono: "bueno" },
              { titulo: "Días con abonos", valor: `${String(conAbonos)} de 30` },
              { titulo: "Mejor día", valor: pesosCortos(mejor) },
            ]}
          />
        </Cuerpo>
      )}
    </Tarjeta>
  );
}

export function ProximosVencimientos({ panorama, className }: P) {
  return (
    <Tarjeta
      titulo="Próximos vencimientos"
      subtitulo="Para gestionar el recordatorio antes del vencimiento"
      className={className}
    >
      {panorama.proximos_vencimientos.length === 0 ? (
        <SinDatos>Sin cuentas próximas a vencer.</SinDatos>
      ) : (
        <ul className="mt-3 flex flex-1 flex-col">
          {panorama.proximos_vencimientos.map((v) => (
            <li key={v.venta_numero} className="flex items-center gap-3 border-t py-2.5">
              <span
                aria-hidden="true"
                className={cn(
                  "flex size-[38px] shrink-0 flex-col items-center justify-center rounded-[10px] leading-none",
                  v.dias <= 3
                    ? "bg-[#fdf3e1] text-[#a25e0b] dark:bg-alerta/15 dark:text-alerta"
                    : "bg-muted text-foreground",
                )}
              >
                <span className="text-sm font-medium">{v.dias}</span>
                <span className="text-[9px]">{v.dias === 1 ? "día" : "días"}</span>
              </span>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-[13px] font-medium">{v.nombre}</span>
                <span className="block text-xs text-muted-foreground">
                  {v.venta_numero} · vence el {fechaCorta(v.vence)}
                </span>
              </span>
              <span className="text-sm whitespace-nowrap">{pesos(v.saldo)}</span>
            </li>
          ))}
        </ul>
      )}
    </Tarjeta>
  );
}

export function AbonosRecientes({
  panorama,
  className,
  puedeEliminar,
}: P & { puedeEliminar: boolean }) {
  const [eliminando, setEliminando] = useState<ReciboResumen | null>(null);
  return (
    <Tarjeta titulo="Abonos recientes" subtitulo="Con su recibo de abono" className={className}>
      {panorama.recibos_recientes.length === 0 ? (
        <SinDatos>Sin abonos registrados.</SinDatos>
      ) : (
        <ul className="mt-3 flex flex-1 flex-col">
          {panorama.recibos_recientes.map((r) => (
            <li key={r.id} className="flex items-center gap-3 border-t py-2.5">
              <span className="min-w-0 flex-1">
                <span className="block truncate text-[13px] font-medium">{r.cliente_nombre}</span>
                <span className="block text-xs text-muted-foreground">
                  {r.numero} · {nombreDelMedio(r.medio_pago)} ·{" "}
                  {new Date(r.fecha).toLocaleDateString("es-CO", {
                    day: "numeric",
                    month: "short",
                  })}
                </span>
              </span>
              <span className="text-sm whitespace-nowrap text-[#1f7a45] dark:text-exito">
                {pesos(r.valor)}
              </span>
              <button
                type="button"
                aria-label={`Abrir el recibo ${r.numero}`}
                onClick={() => {
                  abrirArchivo(getDocumentosReciboUrl(r.id)).catch(() => {
                    toast.error("No fue posible abrir el recibo");
                  });
                }}
                className="inline-flex size-8 items-center justify-center rounded-full bg-muted hover:bg-secondary"
              >
                <FileText className="size-4" aria-hidden="true" />
              </button>
              {puedeEliminar && (
                <button
                  type="button"
                  aria-label={`Eliminar el abono ${r.numero}`}
                  onClick={() => {
                    setEliminando(r);
                  }}
                  className="inline-flex size-8 items-center justify-center rounded-full bg-muted text-muted-foreground hover:text-destructive"
                >
                  <Trash2 className="size-4" aria-hidden="true" />
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {eliminando && (
        <EliminarAbono
          recibo={eliminando}
          alCerrar={() => {
            setEliminando(null);
          }}
        />
      )}
    </Tarjeta>
  );
}

/** Un abono mal registrado se elimina con motivo; la deuda vuelve y el recibo queda tachado (RF-074). */
function EliminarAbono({ recibo, alCerrar }: { recibo: ReciboResumen; alCerrar: () => void }) {
  const [motivo, setMotivo] = useState("");
  const consultas = useQueryClient();
  const eliminar = useCarteraEliminarRecibo();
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
          <Dialog.Title className="text-lg font-medium">
            Eliminar el abono {recibo.numero}
          </Dialog.Title>
          <Dialog.Description className="mt-1.5 text-sm text-muted-foreground">
            El saldo de {recibo.cliente_nombre} aumenta en {pesos(recibo.valor)}. El recibo queda
            marcado como eliminado en el historial y se puede restaurar.
          </Dialog.Description>
          <label htmlFor="motivo-eliminar" className="mt-5 block text-sm font-medium">
            Motivo de la eliminación
          </label>
          <textarea
            id="motivo-eliminar"
            rows={3}
            maxLength={300}
            value={motivo}
            onChange={(e) => {
              setMotivo(e.target.value);
            }}
            placeholder="Ejemplo: registro duplicado"
            className="mt-2 w-full rounded-xl border bg-background px-3 py-2 text-sm outline-none focus:border-primary"
          />
          <div className="mt-6 flex justify-end gap-2">
            <Dialog.Close className="h-10 rounded-full border px-4 text-sm">Cancelar</Dialog.Close>
            <button
              type="button"
              disabled={motivo.trim().length < 5 || eliminar.isPending}
              onClick={() => {
                eliminar.mutate(
                  { reciboId: recibo.id, data: { motivo: motivo.trim() } },
                  {
                    onSuccess: () => {
                      toast.success(`El abono ${recibo.numero} quedó eliminado`, {
                        icon: <RotateCcw className="size-4" />,
                      });
                      void consultas.invalidateQueries();
                      alCerrar();
                    },
                    onError: (e) => {
                      toast.error(
                        e instanceof ErrorApi ? e.message : "No fue posible eliminar el abono",
                      );
                    },
                  },
                );
              }}
              className="h-10 rounded-full bg-destructive px-4 text-sm font-medium text-white disabled:opacity-50"
            >
              {eliminar.isPending ? "Eliminando…" : "Eliminar abono"}
            </button>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
