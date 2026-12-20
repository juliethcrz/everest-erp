import { Zap } from "lucide-react";

import type { EverestApiModulosTableroEsquemasMetaDelMes as Meta } from "@/api/generado/modelos";
import { aNumero, nombreDelMes, pesos, porcentaje } from "@/lib/formato";
import { finDelArco } from "./calculos";

/** La tarjeta de color: cuánto va de la meta, con la frase en cursiva y el ritmo diario. */
export function MetaDelMes({
  meta,
  desde,
  className,
}: {
  meta: Meta;
  desde: string;
  className?: string;
}) {
  const avance = aNumero(meta.avance_pct);
  const fin = finDelArco(avance);
  const ritmoNecesario = meta.ritmo_necesario_diario;
  const atrasada =
    ritmoNecesario !== null && aNumero(meta.ritmo_actual_diario) < aNumero(ritmoNecesario);
  return (
    <section
      className={`flex min-w-0 flex-col rounded-[20px] tarjeta bg-[#dce7fc] p-5 text-[#13254a] md:p-[22px] dark:bg-[#1c2d52] dark:text-[#dbe6fb] ${className ?? ""}`}
    >
      <div className="flex items-center justify-between gap-2">
        <p className="flex items-center gap-2 text-[11px]">
          <span className="flex size-[18px] items-center justify-center rounded-full bg-[#13254a] dark:bg-[#dbe6fb]">
            <Zap
              className="size-2.5 fill-white text-white dark:fill-[#13254a] dark:text-[#13254a]"
              aria-hidden="true"
            />
          </span>
          Meta del mes · En vivo
        </p>
        <span className="rounded-full bg-white px-3 py-1.5 text-xs capitalize dark:bg-white/10">
          {nombreDelMes(desde)}
        </span>
      </div>
      <div className="mt-3.5 flex flex-1 flex-col justify-between gap-3.5">
        <p className="text-[21px] leading-snug">
          Vas en el <span className="text-[32px]">{porcentaje(avance, 0).replace("%", "")}</span>%
          de la meta, <em>a {meta.dias_restantes} días del cierre</em>
        </p>
        <div>
          <svg
            role="img"
            aria-label={`${porcentaje(avance, 0)} de ${pesos(meta.meta)}`}
            viewBox="0 0 220 124"
            className="mx-auto block w-[200px]"
          >
            <path
              d="M20 110 A90 90 0 0 1 200 110"
              fill="none"
              className="stroke-white dark:stroke-white/15"
              strokeWidth="14"
              strokeLinecap="round"
            />
            {avance > 0 && (
              <path
                d={`M20 110 A90 90 0 0 1 ${fin.x.toFixed(1)} ${fin.y.toFixed(1)}`}
                fill="none"
                className="stroke-[#13254a] dark:stroke-[#9bb8f0]"
                strokeWidth="14"
                strokeLinecap="round"
              />
            )}
            <text
              x="110"
              y="100"
              textAnchor="middle"
              fontSize="40"
              fontWeight="300"
              fill="currentColor"
            >
              {porcentaje(avance, 0)}
            </text>
            <text
              x="110"
              y="120"
              textAnchor="middle"
              fontSize="11"
              fill="currentColor"
              opacity="0.75"
            >
              de {pesos(meta.meta)}
            </text>
          </svg>
          <p className="mt-2 text-center text-[13px]">
            {aNumero(meta.falta) > 0 ? (
              <>
                Faltan <strong className="font-semibold">{pesos(meta.falta)}</strong> en{" "}
                <strong className="font-semibold">{meta.dias_restantes} días</strong>
              </>
            ) : (
              <strong className="font-semibold">Meta cumplida</strong>
            )}
          </p>
        </div>
        <dl className="rounded-[14px] bg-white px-3.5 text-xs text-[#13254a] dark:bg-white/10 dark:text-[#dbe6fb]">
          <Fila
            titulo="Ritmo necesario"
            valor={ritmoNecesario === null ? "—" : pesos(ritmoNecesario)}
            porDia={ritmoNecesario !== null}
          />
          <Fila
            titulo="Ritmo actual"
            valor={pesos(meta.ritmo_actual_diario)}
            porDia
            atrasada={atrasada}
          />
          <Fila
            titulo="Equivale a"
            valor={
              meta.ventas_que_faltan === null ? "—" : `${String(meta.ventas_que_faltan)} ventas`
            }
            ultima
          />
        </dl>
      </div>
    </section>
  );
}

function Fila({
  titulo,
  valor,
  porDia,
  atrasada,
  ultima,
}: {
  titulo: string;
  valor: string;
  porDia?: boolean;
  atrasada?: boolean;
  ultima?: boolean;
}) {
  return (
    <div
      className={`flex items-baseline justify-between py-2.5 ${ultima ? "" : "border-b border-[#eef1f6] dark:border-white/10"}`}
    >
      <dt className="opacity-80">{titulo}</dt>
      <dd className={`text-base ${atrasada ? "text-[#a25e0b] dark:text-alerta" : ""}`}>
        {valor}
        {porDia && <span className="text-[11px] opacity-70">/día</span>}
      </dd>
    </div>
  );
}
