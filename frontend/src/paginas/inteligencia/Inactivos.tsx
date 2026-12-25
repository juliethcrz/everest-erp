import { MessageCircle } from "lucide-react";

import { useInteligenciaClientesInactivos } from "@/api/generado/inteligencia/inteligencia";
import type { SegmentoRFM } from "@/api/generado/modelos";
import { Cargando, ErrorDeCarga, SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { pesos } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { CHIP_SEGMENTO, nombreDelSegmento } from "../clientes/segmentos";

/** Clientes que superaron su frecuencia habitual de compra, con el mensaje de reactivación. */
export function Inactivos({ className }: { className?: string }) {
  const consulta = useInteligenciaClientesInactivos();
  const lista = consulta.data ?? [];
  return (
    <Tarjeta
      titulo="Reactivación de clientes inactivos"
      subtitulo="Clientes que superaron su frecuencia habitual de compra"
      className={className}
    >
      {consulta.isPending ? (
        <Cargando />
      ) : consulta.error ? (
        <ErrorDeCarga error={consulta.error} />
      ) : lista.length === 0 ? (
        <SinDatos>Ningún cliente superó su frecuencia habitual de compra.</SinDatos>
      ) : (
        <ul className="mt-3 flex flex-col">
          {lista.map((c) => {
            const segmento = c.segmento as SegmentoRFM;
            return (
              <li key={c.cliente_id} className="flex items-center gap-3 border-t py-3">
                <div className="min-w-0 flex-1">
                  <p className="flex flex-wrap items-center gap-2">
                    <span className="truncate text-sm font-medium">{c.nombre}</span>
                    {segmento in CHIP_SEGMENTO && (
                      <span
                        className={cn(
                          "rounded-full px-2 py-0.5 text-[11px] font-medium",
                          CHIP_SEGMENTO[segmento],
                        )}
                      >
                        {nombreDelSegmento(segmento)}
                      </span>
                    )}
                  </p>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    {c.dias_sin_comprar} días sin compras · frecuencia habitual{" "}
                    {c.suele_volver_cada} días · compra mensual {pesos(c.compra_mensual)}
                  </p>
                </div>
                {c.url_whatsapp && c.autoriza_contacto ? (
                  <a
                    href={c.url_whatsapp}
                    target="_blank"
                    rel="noreferrer"
                    aria-label={`Enviar mensaje de reactivación a ${c.nombre}`}
                    className="inline-flex h-8 shrink-0 items-center gap-1.5 rounded-full border bg-card px-3 text-xs font-medium hover:bg-muted"
                  >
                    <MessageCircle className="size-3.5 text-[#1f9d55]" aria-hidden="true" />
                    <span className="hidden sm:inline">Contactar</span>
                  </a>
                ) : (
                  <span className="w-24 text-right text-[11px] leading-tight text-muted-foreground">
                    {c.url_whatsapp ? "Sin autorización de contacto" : "Sin celular"}
                  </span>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </Tarjeta>
  );
}
