import { MessageCircle } from "lucide-react";

import { useInteligenciaCobroPrioritario } from "@/api/generado/inteligencia/inteligencia";
import { Cargando, ErrorDeCarga, SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { aNumero, pesos } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { probabilidad } from "./textos";

const BOTON =
  "inline-flex h-8 shrink-0 items-center gap-1.5 rounded-full bg-[#1f9d55] px-3 text-xs font-medium text-white hover:opacity-90";

/** Cartera vencida en el orden en que conviene gestionarla: saldo, mora y probabilidad de pago. */
export function Cobro({ className }: { className?: string }) {
  const consulta = useInteligenciaCobroPrioritario();
  const lista = consulta.data ?? [];
  return (
    <Tarjeta
      titulo="Gestión de cobro"
      subtitulo="Cartera pendiente ordenada por saldo, días de mora y probabilidad de pago"
      className={className}
    >
      {consulta.isPending ? (
        <Cargando />
      ) : consulta.error ? (
        <ErrorDeCarga error={consulta.error} />
      ) : lista.length === 0 ? (
        <SinDatos>Sin cartera pendiente.</SinDatos>
      ) : (
        <ol className="mt-3 flex flex-col">
          {lista.map((c, i) => {
            const prob = probabilidad(c.probabilidad_de_pago);
            const alDia = aNumero(c.vencido) === 0;
            return (
              <li key={c.cliente_id} className="flex items-center gap-3 border-t py-3">
                <span className="w-5 text-right text-xs text-muted-foreground">{i + 1}</span>
                <div className="min-w-0 flex-1">
                  <p className="flex items-baseline justify-between gap-2">
                    <span className="truncate text-sm font-medium">{c.nombre}</span>
                    <span
                      className={cn("text-sm whitespace-nowrap", alDia && "text-muted-foreground")}
                    >
                      {pesos(alDia ? c.saldo : c.vencido)}
                    </span>
                  </p>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    {alDia
                      ? "Al día · saldo por vencer"
                      : `${String(c.dias_de_mora)} días de mora · saldo total ${pesos(c.saldo)}`}
                  </p>
                  <span className="mt-1.5 flex items-center gap-2">
                    <span
                      aria-hidden="true"
                      className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted"
                    >
                      <span
                        className={cn(
                          "block h-full rounded-full",
                          prob >= 70
                            ? "bg-[#3dbe8b]"
                            : prob >= 40
                              ? "bg-[#f2b544]"
                              : "bg-[#e0524f]",
                        )}
                        style={{ width: `${String(prob)}%` }}
                      />
                    </span>
                    <span className="w-28 text-right text-[11px] text-muted-foreground">
                      Prob. de pago {prob} %
                    </span>
                  </span>
                </div>
                {c.url_whatsapp ? (
                  <a
                    href={c.url_whatsapp}
                    target="_blank"
                    rel="noreferrer"
                    aria-label={`Cobrar por WhatsApp a ${c.nombre}`}
                    className={BOTON}
                  >
                    <MessageCircle className="size-3.5" aria-hidden="true" />
                    <span className="hidden sm:inline">Cobrar</span>
                  </a>
                ) : (
                  <span className="w-20 text-right text-[11px] text-muted-foreground">
                    Sin celular
                  </span>
                )}
              </li>
            );
          })}
        </ol>
      )}
    </Tarjeta>
  );
}
