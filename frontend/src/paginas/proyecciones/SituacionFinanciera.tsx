import type { Partida } from "@/api/generado/modelos";
import { useProyeccionesBalance } from "@/api/generado/proyecciones/proyecciones";
import { Cargando, ErrorDeCarga, Mosaicos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { aNumero, porcentaje } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { contable } from "./textos";

function Bloque({
  titulo,
  partidas,
  total,
  vacio,
}: {
  titulo: string;
  partidas: Partida[];
  total: string;
  vacio?: string;
}) {
  return (
    <div className="mt-3">
      <p className="rounded-[10px] bg-muted px-3 py-2 text-[11px] font-medium tracking-wide text-muted-foreground uppercase">
        {titulo}
      </p>
      <table className="w-full text-[13px]">
        <tbody className="[&_td]:px-3 [&_td]:py-2">
          {partidas.length === 0 && vacio && (
            <tr>
              <td colSpan={3} className="text-[12px] text-muted-foreground">
                {vacio}
              </td>
            </tr>
          )}
          {partidas.map((p) => (
            <Fila key={p.nombre} p={p} />
          ))}
          <tr className="border-t font-medium">
            <td>Total {titulo.toLowerCase()}</td>
            <td className="text-right whitespace-nowrap">{contable(total)}</td>
            <td />
          </tr>
        </tbody>
      </table>
    </div>
  );
}

function Fila({ p }: { p: Partida }) {
  return (
    <>
      <tr>
        <td>{p.nombre}</td>
        <td
          className={cn(
            "text-right whitespace-nowrap",
            aNumero(p.valor) < 0 && "text-[#c23030] dark:text-destructive",
          )}
        >
          {contable(p.valor)}
        </td>
        <td className="w-14 text-right text-[11px] text-muted-foreground">
          {porcentaje(p.participacion_pct)}
        </td>
      </tr>
      {(p.detalle ?? []).map((s) => (
        <tr key={s.nombre} className="text-[12px] text-muted-foreground">
          <td className="pl-7!">{s.nombre}</td>
          <td className="text-right whitespace-nowrap">{contable(s.valor)}</td>
          <td />
        </tr>
      ))}
    </>
  );
}

/** Estado de situación financiera a hoy, con partidas corrientes y no corrientes. */
export function SituacionFinanciera() {
  const consulta = useProyeccionesBalance();
  const b = consulta.data;
  if (consulta.isPending)
    return (
      <Tarjeta>
        <Cargando />
      </Tarjeta>
    );
  if (!b)
    return (
      <Tarjeta>
        <ErrorDeCarga error={consulta.error} />
      </Tarjeta>
    );
  const fecha = new Date(`${b.fecha}T12:00:00`).toLocaleDateString("es-CO", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });

  return (
    <>
      {!b.caja_contada && (
        <p
          role="status"
          className="rounded-[16px] border border-[#f5dca8] bg-[#fdf3e1] px-4 py-3 text-[13px] text-[#7a4a0a] dark:border-[#a25e0b]/50 dark:bg-[#a25e0b]/15 dark:text-[#f4c983]"
        >
          El efectivo no se ha contado: el activo corriente está incompleto. Regístrelo en
          Decisiones de la administración.
        </p>
      )}
      <div className="grid grid-cols-1 gap-3 xl:grid-cols-2 xl:gap-4">
        <Tarjeta titulo="Activo" subtitulo={`Estado de situación financiera al ${fecha}`}>
          <Bloque
            titulo="Activo corriente"
            partidas={b.activo_corriente}
            total={b.total_activo_corriente}
          />
          <Bloque
            titulo="Activo no corriente"
            partidas={b.activo_no_corriente}
            total={b.total_activo_no_corriente}
            vacio="Sin propiedades, planta y equipo registrados"
          />
          <div className="mt-4 flex justify-between rounded-[12px] bg-[#0f2347] px-4 py-3 text-[15px] font-medium text-white">
            <span>Total activos</span>
            <span>{contable(b.total_activos)}</span>
          </div>
        </Tarjeta>
        <Tarjeta
          titulo="Pasivo y patrimonio"
          subtitulo="Obligaciones con terceros y recursos propios"
        >
          <Bloque
            titulo="Pasivo corriente"
            partidas={b.pasivo_corriente}
            total={b.total_pasivo_corriente}
            vacio="Sin obligaciones pendientes"
          />
          <Bloque titulo="Patrimonio" partidas={b.patrimonio} total={b.total_patrimonio} />
          <div className="mt-4 flex justify-between rounded-[12px] bg-[#0f2347] px-4 py-3 text-[15px] font-medium text-white">
            <span>Total pasivo y patrimonio</span>
            <span>{contable(aNumero(b.total_pasivos) + aNumero(b.total_patrimonio))}</span>
          </div>
        </Tarjeta>
      </div>
      <Tarjeta titulo="Indicadores financieros" subtitulo="Liquidez y endeudamiento a la fecha">
        <div className="mt-3" />
        <Mosaicos
          items={[
            { titulo: "Capital de trabajo", valor: contable(b.capital_de_trabajo) },
            {
              titulo: "Razón corriente",
              valor:
                b.razon_corriente === null
                  ? "Sin pasivos"
                  : `${String(aNumero(b.razon_corriente)).replace(".", ",")} veces`,
            },
            { titulo: "Endeudamiento", valor: porcentaje(b.endeudamiento_pct) },
          ]}
        />
        <p className="mt-3 text-[11px] text-muted-foreground">
          Presentación de partidas corrientes y no corrientes según la NIIF para las Pymes (sección
          4). El patrimonio se obtiene por diferencia entre activos y pasivos.
        </p>
      </Tarjeta>
    </>
  );
}
