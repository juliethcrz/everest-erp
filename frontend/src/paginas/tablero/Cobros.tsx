import { MessageCircle } from "lucide-react";

import { useCarteraListarDeudores } from "@/api/generado/cartera/cartera";
import type { DeudorSalida } from "@/api/generado/modelos";
import { aNumero, pesos } from "@/lib/formato";

import {
  Cargando,
  EnlacePildora,
  ErrorDeCarga,
  SinDatos,
  Tarjeta,
} from "@/componentes/tarjetas/Tarjeta";
import { enlaceWhatsApp } from "./calculos";

function Estado({ deudor }: { deudor: DeudorSalida }) {
  const enMora = deudor.dias_mora > 0;
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap">
      <span className={`size-[7px] rounded-full ${enMora ? "bg-[#d93a3a]" : "bg-[#1f9d55]"}`} />
      {enMora ? `${String(deudor.dias_mora)} días en mora` : "Al día"}
    </span>
  );
}

function BotonCobrar({ deudor }: { deudor: DeudorSalida }) {
  const enlace = enlaceWhatsApp(deudor);
  const clase = "inline-flex size-[34px] shrink-0 items-center justify-center rounded-full";
  if (!enlace) {
    return (
      <span className={`${clase} bg-muted text-muted-foreground`} title="Sin celular registrado">
        <MessageCircle className="size-3.5" aria-hidden="true" />
        <span className="sr-only">{deudor.nombre} no tiene celular registrado</span>
      </span>
    );
  }
  return (
    <a
      href={enlace}
      target="_blank"
      rel="noopener noreferrer"
      aria-label={`Cobrar por WhatsApp a ${deudor.nombre}`}
      className={`${clase} bg-[#e8effd] text-[#2e7cf6] transition-colors hover:bg-[#d6e4fc] dark:bg-secondary`}
    >
      <MessageCircle className="size-3.5" aria-hidden="true" />
    </a>
  );
}

/** Los clientes que hay que cobrar primero: los de la deuda más antigua. */
export function Cobros({ className }: { className?: string }) {
  const { data, error, isPending } = useCarteraListarDeudores({ limite: 5 });
  const deudores = data?.elementos ?? [];
  return (
    <Tarjeta
      titulo="Prioridad de cobro"
      subtitulo="Ordenado por antigüedad de la deuda"
      accion={<EnlacePildora to="/cartera">Ver cartera</EnlacePildora>}
      className={className}
    >
      {isPending ? (
        <Cargando />
      ) : error ? (
        <ErrorDeCarga error={error} />
      ) : deudores.length === 0 ? (
        <SinDatos>Sin cuentas por cobrar pendientes.</SinDatos>
      ) : (
        <>
          <div className="mt-3 hidden overflow-x-auto md:block">
            <table className="w-full border-separate border-spacing-0 overflow-clip rounded-xl text-[13px]">
              <thead>
                <tr className="text-left text-xs text-muted-foreground">
                  <th scope="col" className="w-[32%] bg-muted px-3 py-2.5 font-medium">
                    Cliente
                  </th>
                  <th scope="col" className="w-[16%] bg-muted px-3 py-2.5 font-medium">
                    Fecha de la deuda
                  </th>
                  <th scope="col" className="w-[16%] bg-muted px-3 py-2.5 text-right font-medium">
                    Saldo
                  </th>
                  <th scope="col" className="w-[14%] bg-muted px-3 py-2.5 text-right font-medium">
                    Vencido
                  </th>
                  <th scope="col" className="w-[14%] bg-muted px-3 py-2.5 font-medium">
                    Estado
                  </th>
                  <th scope="col" className="w-[8%] bg-muted px-3 py-2.5 text-center font-medium">
                    Cobrar
                  </th>
                </tr>
              </thead>
              <tbody className="[&_td]:border-b [&_th]:border-b [&_tr:last-child>*]:border-b-0">
                {deudores.map((d) => (
                  <tr key={d.cliente_id}>
                    <th scope="row" className="px-3 py-2.5 text-left font-normal">
                      {d.nombre}
                    </th>
                    <td className="px-3 py-2.5">
                      {new Date(d.deuda_desde).toLocaleDateString("es-CO", {
                        day: "numeric",
                        month: "short",
                      })}
                    </td>
                    <td className="px-3 py-2.5 text-right">{pesos(d.deuda)}</td>
                    <td className="px-3 py-2.5 text-right">
                      {aNumero(d.vencido) > 0 ? pesos(d.vencido) : "—"}
                    </td>
                    <td className="px-3 py-2.5">
                      <Estado deudor={d} />
                    </td>
                    <td className="px-3 py-2.5 text-center">
                      <BotonCobrar deudor={d} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <ul className="mt-2.5 md:hidden">
            {deudores.map((d) => (
              <li key={d.cliente_id} className="flex items-center gap-3 border-t py-3">
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-[13px] font-medium">{d.nombre}</span>
                  <span className="mt-0.5 block text-[11px]">
                    <Estado deudor={d} />
                  </span>
                </span>
                <span className="text-sm">{pesos(d.deuda)}</span>
                <BotonCobrar deudor={d} />
              </li>
            ))}
          </ul>
        </>
      )}
    </Tarjeta>
  );
}
