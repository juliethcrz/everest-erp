import { useEstadisticasResumenClientes } from "@/api/generado/estadisticas/estadisticas";
import type { Vista } from "@/api/generado/modelos";
import { Cargando, ErrorDeCarga, SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { aNumero, mesCorto, pesos, pesosCortos, porcentaje } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { CHIP_SEGMENTO, nombreDelSegmento } from "../clientes/segmentos";
import { cadaDias, calor, textoSobreCalor } from "./textos";

function Dato({
  titulo,
  valor,
  nota,
  malo,
}: {
  titulo: string;
  valor: string;
  nota?: string;
  malo?: boolean;
}) {
  return (
    <div className="min-w-0 rounded-[14px] bg-muted px-3.5 py-3">
      <p className="text-[10px] font-semibold tracking-[0.08em] text-muted-foreground uppercase">
        {titulo}
      </p>
      <p
        className={cn(
          "mt-1 truncate text-xl font-light",
          malo && "text-[#c23030] dark:text-[#f19a9a]",
        )}
      >
        {valor}
      </p>
      {nota && <p className="mt-0.5 truncate text-[11px] text-muted-foreground">{nota}</p>}
    </div>
  );
}

/** Bloques 9, 10 y 11: quién llega, quién vuelve, quién se va y cuánto vale cada cliente. */
export function Clientes({ vista, mes }: { vista: Vista; mes: string }) {
  const consulta = useEstadisticasResumenClientes(
    { vista, mes },
    { query: { placeholderData: (p) => p } },
  );
  const d = consulta.data;
  if (consulta.isPending)
    return (
      <Tarjeta>
        <Cargando />
      </Tarjeta>
    );
  if (!d)
    return (
      <Tarjeta>
        <ErrorDeCarga error={consulta.error} />
      </Tarjeta>
    );
  const m = d.movimiento;
  const v = d.valor_de_vida;
  const c = d.concentracion;
  const columnas = Math.max(0, ...d.cohortes.map((x) => x.retencion_pct.length));

  return (
    <>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 md:gap-3.5 xl:gap-4">
        <Tarjeta
          titulo="Adquisición, recompra y abandono"
          subtitulo="Movimiento de la base de clientes en el período"
        >
          <div className="mt-4 grid grid-cols-2 gap-2.5">
            <Dato
              titulo="Nuevos"
              valor={String(m.nuevos)}
              nota={`ventas ${pesosCortos(m.ventas_nuevos)}`}
            />
            <Dato
              titulo="Recurrentes"
              valor={String(m.recurrentes)}
              nota={`ventas ${pesosCortos(m.ventas_recurrentes)}`}
            />
            <Dato
              titulo="Perdidos (90 días)"
              valor={String(m.perdidos)}
              nota={`valor histórico ${pesosCortos(m.valor_historico_perdidos)}`}
              malo={m.perdidos > 0}
            />
            <Dato
              titulo="Balance"
              valor={`${m.balance > 0 ? "+" : ""}${String(m.balance)}`}
              nota="nuevos menos perdidos"
              malo={m.balance < 0}
            />
          </div>
          {d.retencion_6_meses_pct !== null && (
            <p className="mt-3 text-[13px]">
              Retención a seis meses:{" "}
              <span className="font-medium">{porcentaje(d.retencion_6_meses_pct, 0)}</span> de los
              clientes nuevos.
            </p>
          )}
        </Tarjeta>
        <Tarjeta titulo="Valor del cliente" subtitulo="Promedios desde la primera compra">
          <div className="mt-4 grid grid-cols-2 gap-2.5">
            <Dato
              titulo="Compra acumulada"
              valor={pesosCortos(v.valor_promedio)}
              nota={`en ${new Intl.NumberFormat("es-CO", { maximumFractionDigits: 1 }).format(aNumero(v.compras_promedio))} compras`}
            />
            <Dato
              titulo="Utilidad generada"
              valor={pesosCortos(v.ganancia_promedio)}
              nota={`${String(v.clientes_con_compras)} clientes con compras`}
            />
            <Dato titulo="Frecuencia de compra" valor={cadaDias(v.dias_entre_compras)} />
            <Dato
              titulo="Umbral de inactividad"
              valor={v.dias_limite_regreso === null ? "—" : `${String(v.dias_limite_regreso)} días`}
              nota="el 80 % recompra antes de este plazo"
            />
          </div>
          <p className="mt-3 text-[13px] text-muted-foreground">
            Concentración: los 5 principales clientes generan el{" "}
            <span className="font-medium text-foreground">{porcentaje(c.top_5_pct, 0)}</span> y el
            20 % principal, el{" "}
            <span className="font-medium text-foreground">{porcentaje(c.top_20_pct, 0)}</span>
            {c.municipio_principal && c.municipio_principal_pct !== null && (
              <>
                . {c.municipio_principal} reúne el{" "}
                <span className="font-medium text-foreground">
                  {porcentaje(c.municipio_principal_pct, 0)}
                </span>
              </>
            )}
            .
          </p>
        </Tarjeta>
      </div>

      <Tarjeta
        titulo="Grupos de clientes"
        subtitulo="Segmentación RFM y acción recomendada por segmento"
      >
        {d.grupos.length === 0 ? (
          <SinDatos>Sin clientes registrados.</SinDatos>
        ) : (
          <ul className="mt-3 grid gap-2.5 md:grid-cols-2 xl:grid-cols-3">
            {d.grupos.map((g) => (
              <li key={g.segmento} className="flex flex-col rounded-[16px] border p-3.5">
                <p className="flex items-center justify-between gap-2">
                  <span
                    className={cn(
                      "rounded-full px-2.5 py-0.5 text-xs font-medium",
                      CHIP_SEGMENTO[g.segmento],
                    )}
                  >
                    {nombreDelSegmento(g.segmento)}
                  </span>
                  <span className="text-sm font-medium">
                    {g.clientes} {g.clientes === 1 ? "cliente" : "clientes"}
                  </span>
                </p>
                <p className="mt-2.5 text-xs text-muted-foreground">
                  Ventas {pesos(g.valor)} · utilidad {pesos(g.ganancia)}
                  {g.vuelven_cada_dias !== null && ` · recompra ${cadaDias(g.vuelven_cada_dias)}`}
                </p>
                <p className="mt-2 text-[13px] leading-snug">{g.accion}</p>
              </li>
            ))}
          </ul>
        )}
      </Tarjeta>

      <Tarjeta
        titulo="Retención por cohorte"
        subtitulo="Filas: mes de adquisición · columnas: meses transcurridos"
      >
        {d.cohortes.length === 0 ? (
          <SinDatos>Sin cohortes de clientes nuevos.</SinDatos>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[560px] border-separate border-spacing-1 text-center text-[11px]">
              <thead>
                <tr className="text-muted-foreground">
                  <th scope="col" className="text-left font-medium">
                    Llegaron
                  </th>
                  <th scope="col" className="font-medium">
                    Nuevos
                  </th>
                  {Array.from({ length: columnas }, (_, i) => (
                    <th key={i} scope="col" className="font-medium">
                      {i === 0 ? "Mes 0" : `+${String(i)}`}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {d.cohortes.map((fila) => (
                  <tr key={fila.mes}>
                    <th
                      scope="row"
                      className="pr-2 text-left text-[13px] font-normal whitespace-nowrap"
                    >
                      {mesCorto(fila.mes)} {fila.mes.slice(2, 4)}
                    </th>
                    <td className="text-[13px]">{fila.nuevos}</td>
                    {Array.from({ length: columnas }, (_, i) => {
                      const valor = fila.retencion_pct[i];
                      const n = valor === null || valor === undefined ? null : aNumero(valor);
                      return (
                        <td
                          key={i}
                          style={{ background: calor(n) }}
                          className={cn("h-8 rounded-[8px] tabular-nums", textoSobreCalor(n))}
                        >
                          {n === null ? "" : porcentaje(n, 0)}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Tarjeta>
    </>
  );
}
