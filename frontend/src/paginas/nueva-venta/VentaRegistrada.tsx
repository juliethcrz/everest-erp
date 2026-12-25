import { Link } from "@tanstack/react-router";
import { Check, FileText, MessageCircle, Plus } from "lucide-react";
import { toast } from "sonner";

import { useDocumentosWhatsappVenta } from "@/api/generado/documentos/documentos";
import type { VentaSalida } from "@/api/generado/modelos";
import { FondoMontana } from "@/componentes/tarjetas/FondoMontana";
import { aNumero, pesos } from "@/lib/formato";
import { iniciales } from "@/lib/texto";
import { cn } from "@/lib/utils";

import { abrirComprobante } from "../ventas/acciones";
import { HISTORIAL } from "./estado";
import { partesDelPago } from "./pagos";

interface Props {
  venta: VentaSalida;
  /** Cupo que tenía antes de la venta; null si no tiene crédito. */
  cupoDisponible: number | null;
  vence: string | null;
  alNuevaVenta: () => void;
}

export function VentaRegistrada({ venta, cupoDisponible, vence, alNuevaVenta }: Props) {
  const whatsapp = useDocumentosWhatsappVenta(venta.id);
  const { pagadoHoy, fiado, partes } = partesDelPago(venta);
  const total = aNumero(venta.total);
  const unidades = venta.items.reduce((s, i) => s + i.cantidad, 0);
  const cuando = new Date(venta.fecha);
  const comoPago = partes
    .filter((p) => p.nombre !== "A crédito")
    .map((p) => p.nombre)
    .join(" + ");
  const fichas = [
    {
      titulo: "Total",
      valor: pesos(total),
      nota: `${String(unidades)} ${unidades === 1 ? "unidad" : "unidades"} · ${String(venta.items.length)} ${venta.items.length === 1 ? "producto" : "productos"}`,
      clase: "bg-muted",
    },
    {
      titulo: "Pagado hoy",
      valor: pesos(pagadoHoy),
      nota: comoPago || "Sin pago",
      clase: "bg-[#e9f6ef] text-[#1f7a45] dark:bg-exito/15 dark:text-exito",
    },
    ...(fiado > 0
      ? [
          {
            titulo: "Saldo a crédito",
            valor: pesos(fiado),
            nota: vence ? `Vence el ${vence}` : "En Cartera",
            clase:
              "border-[1.5px] border-[#f2cc86] bg-[#fff4e0] text-[#8a5a0b] dark:border-alerta/40 dark:bg-alerta/10 dark:text-alerta",
          },
        ]
      : []),
  ];

  return (
    <section
      aria-labelledby="venta-registrada"
      className="mx-auto mt-2 w-full max-w-[1000px] overflow-hidden rounded-[24px] tarjeta bg-card md:mt-6"
    >
      <div className="relative isolate overflow-hidden bg-[#0f2347] px-5 py-6 text-white md:px-11 md:py-9">
        <FondoMontana oscura />
        <div className="flex items-center gap-4 md:gap-5">
          <span
            aria-hidden="true"
            className="flex size-12 shrink-0 items-center justify-center rounded-full bg-[#3dbe8b] shadow-[0_0_0_8px_rgb(61_190_139/0.22)] md:size-14"
          >
            <Check className="size-6 md:size-7" />
          </span>
          <div className="min-w-0">
            <h1
              id="venta-registrada"
              className="text-2xl font-normal tracking-tight md:text-[32px]"
            >
              Venta registrada
            </h1>
            <p className="mt-1 text-[13px] text-[#c9d5ec] md:text-sm">
              {venta.numero} ·{" "}
              {cuando.toLocaleDateString("es-CO", { day: "numeric", month: "long" })},{" "}
              {cuando.toLocaleTimeString("es-CO", { hour: "numeric", minute: "2-digit" })}
            </p>
          </div>
        </div>
      </div>
      <div className="px-5 pt-6 pb-7 md:px-11 md:pt-8 md:pb-9">
        <div className="flex items-center gap-3.5">
          <span
            aria-hidden="true"
            className="flex size-11 shrink-0 items-center justify-center rounded-full bg-[#1f7a72] text-sm font-semibold text-white"
          >
            {iniciales(venta.cliente_nombre)}
          </span>
          <div className="min-w-0">
            <p className="truncate text-base font-medium">{venta.cliente_nombre}</p>
            {fiado > 0 && cupoDisponible !== null && (
              <p className="mt-0.5 text-[13px] text-muted-foreground">
                Cupo disponible: {pesos(Math.max(0, cupoDisponible - fiado))}
              </p>
            )}
          </div>
        </div>
        <dl
          className={cn(
            "mt-6 grid grid-cols-1 gap-3 md:gap-4",
            fichas.length === 3 ? "sm:grid-cols-3" : "sm:grid-cols-2",
          )}
        >
          {fichas.map((f) => (
            <div key={f.titulo} className={cn("min-w-0 rounded-[18px] px-[22px] py-5", f.clase)}>
              <dt className="text-[11px] font-semibold tracking-[0.08em] uppercase opacity-80">
                {f.titulo}
              </dt>
              <dd className="mt-2 text-[28px] font-light whitespace-nowrap">{f.valor}</dd>
              <dd className="mt-1 truncate text-xs opacity-80">{f.nota}</dd>
            </div>
          ))}
        </dl>
        {partes.length > 1 && (
          <div className="mt-6">
            <div
              role="img"
              aria-label={partes.map((p) => `${p.nombre} ${pesos(p.valor)}`).join(", ")}
              className="flex h-3 gap-[3px] overflow-hidden rounded-full"
            >
              {partes.map((p) => (
                <span
                  key={p.nombre}
                  style={{ width: `${String((p.valor / total) * 100)}%`, background: p.color }}
                />
              ))}
            </div>
            <ul className="mt-2.5 flex flex-wrap gap-x-[18px] gap-y-1 text-xs text-muted-foreground">
              {partes.map((p) => (
                <li key={p.nombre} className="inline-flex items-center gap-1.5">
                  <span
                    aria-hidden="true"
                    className="size-[9px] rounded-[3px]"
                    style={{ background: p.color }}
                  />
                  {p.nombre} {pesos(p.valor)}
                </li>
              ))}
            </ul>
          </div>
        )}
        <div className="mt-8 grid grid-cols-1 gap-3 sm:grid-cols-3">
          <button
            type="button"
            onClick={() => {
              abrirComprobante(venta.id).catch(() => {
                toast.error("No fue posible abrir el comprobante");
              });
            }}
            className="inline-flex h-12 items-center justify-center gap-2 rounded-full border bg-card text-sm font-medium hover:bg-muted"
          >
            <FileText className="size-4" aria-hidden="true" />
            Comprobante PDF
          </button>
          {whatsapp.data?.autoriza_tratamiento_datos ? (
            <a
              href={whatsapp.data.url_whatsapp}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex h-12 items-center justify-center gap-2 rounded-full bg-[#e8effd] text-sm font-medium text-[#2563d9] hover:bg-[#d6e4fc] dark:bg-primary/15 dark:text-[#8db6fa]"
            >
              <MessageCircle className="size-4" aria-hidden="true" />
              Enviar por WhatsApp
            </a>
          ) : (
            <span className="inline-flex h-12 items-center justify-center rounded-full bg-muted px-4 text-center text-xs text-muted-foreground">
              {whatsapp.data
                ? "Sin autorización de mensajes por WhatsApp"
                : "Preparando el mensaje…"}
            </span>
          )}
          <button
            type="button"
            onClick={alNuevaVenta}
            autoFocus
            className="inline-flex h-12 items-center justify-center gap-2 rounded-full bg-[#0e0f11] text-sm font-medium text-white hover:opacity-90 dark:bg-white dark:text-[#0e0f11]"
          >
            <Plus className="size-4" aria-hidden="true" />
            Nueva venta
          </button>
        </div>
        <div className="mt-5 flex flex-wrap justify-between gap-2 text-[13px] text-muted-foreground">
          <Link to={HISTORIAL} className="underline underline-offset-4">
            Ver en el historial de ventas
          </Link>
          <span>Inventario actualizado{fiado > 0 ? " y crédito registrado en Cartera" : ""}.</span>
        </div>
      </div>
    </section>
  );
}
