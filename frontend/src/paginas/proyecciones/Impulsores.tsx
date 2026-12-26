import { History, SlidersHorizontal, Undo2 } from "lucide-react";
import { useState } from "react";

import type { Base, ClaveImpulsor, Impulsor, Supuestos } from "@/api/generado/modelos";
import { Sparkline } from "@/componentes/graficas/Sparkline";
import { EnlacePildora, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { aNumero, pesos } from "@/lib/formato";
import { paleta } from "@/lib/paleta";
import { useTema } from "@/lib/tema";
import { cn } from "@/lib/utils";

import { AjustarImpulsor } from "./AjustarImpulsor";
import { Decisiones } from "./Decisiones";
import { HistorialAjustes } from "./HistorialAjustes";
import { GRUPOS_DE_IMPULSORES, IMPULSOR } from "./textos";
import { useRestablecer } from "./useRestablecer";

const CHIP = {
  calculado: "bg-muted text-muted-foreground",
  ajustado: "bg-[#e8effd] text-[#2563d9] dark:bg-[#2563d9]/25 dark:text-[#9bb8f0]",
  fuera: "bg-[#fdf3e1] text-[#a25e0b] dark:bg-[#a25e0b]/25 dark:text-[#f4c983]",
};

/** Los factores de la venta proyectada, con su evidencia, y las decisiones de la administración. */
export function Impulsores({ base, supuestos }: { base: Base; supuestos: Supuestos }) {
  const [ajustando, setAjustando] = useState<Impulsor | null>(null);
  const [historial, setHistorial] = useState(false);
  const porClave = Object.fromEntries(base.impulsores.map((i) => [i.clave, i])) as Record<
    ClaveImpulsor,
    Impulsor
  >;

  return (
    <Tarjeta
      titulo="Impulsores del modelo"
      subtitulo="Venta de un mes normal = clientes × compras por cliente × ticket promedio. Cada impulsor sale de la historia y puede ajustarse con justificación."
      accion={
        <button
          type="button"
          onClick={() => {
            setHistorial(true);
          }}
          className="inline-flex h-9 shrink-0 items-center gap-1.5 rounded-full border bg-card px-3.5 text-[13px] hover:bg-muted"
        >
          <History className="size-3.5" aria-hidden="true" />
          <span className="max-sm:sr-only">Historial de ajustes</span>
        </button>
      }
    >
      <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
        {GRUPOS_DE_IMPULSORES.map((grupo) => (
          <Grupo key={grupo.titulo} titulo={grupo.titulo}>
            {grupo.claves.map((clave) => (
              <Ficha
                key={clave}
                impulsor={porClave[clave]}
                alAjustar={() => {
                  setAjustando(porClave[clave]);
                }}
              />
            ))}
            {grupo.claves.includes("TENDENCIA") && <Temporada base={base} />}
          </Grupo>
        ))}
        <Grupo titulo="D · Decisiones de la administración">
          <Decisiones supuestos={supuestos} />
          <div className="mt-1 flex items-center justify-between gap-2 border-t pt-3 text-[13px]">
            <span className="text-muted-foreground">Gastos fijos registrados</span>
            <span className="font-medium">{pesos(base.gastos_fijos)}</span>
          </div>
          <EnlacePildora to="/gastos?vista=fijos">Ver gastos fijos</EnlacePildora>
        </Grupo>
      </div>
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-[14px] bg-muted px-4 py-3 text-[13px]">
        <span className="text-muted-foreground">Venta base de un mes normal</span>
        <span className="font-medium">
          {IMPULSOR.CLIENTES.formato(base.clientes_por_mes)} ×{" "}
          {IMPULSOR.FRECUENCIA.formato(
            aNumero(base.ventas_por_mes) / (aNumero(base.clientes_por_mes) || 1),
          )}{" "}
          × {pesos(base.ticket_promedio)} = {pesos(base.base_mensual)}
        </span>
      </div>
      {ajustando && (
        <AjustarImpulsor
          impulsor={ajustando}
          meses={base.meses_usados}
          alCerrar={() => {
            setAjustando(null);
          }}
        />
      )}
      {historial && (
        <HistorialAjustes
          alCerrar={() => {
            setHistorial(false);
          }}
        />
      )}
    </Tarjeta>
  );
}

function Grupo({ titulo, children }: { titulo: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-3 rounded-[16px] border p-4">
      <h3 className="text-[11px] font-medium tracking-wide text-[#2563d9] uppercase dark:text-[#9bb8f0]">
        {titulo}
      </h3>
      {children}
    </section>
  );
}

function Ficha({ impulsor, alAjustar }: { impulsor: Impulsor; alAjustar: () => void }) {
  const d = IMPULSOR[impulsor.clave];
  const p = paleta(useTema());
  const restablecer = useRestablecer(impulsor.clave);
  const estado = impulsor.fuera_de_rango ? "fuera" : impulsor.ajuste ? "ajustado" : "calculado";
  const rango =
    impulsor.minimo === null || impulsor.maximo === null
      ? null
      : impulsor.clave === "TENDENCIA"
        ? `Intervalo del 80 %: ${d.formato(impulsor.minimo)} a ${d.formato(impulsor.maximo)}`
        : `Rango observado: ${d.formato(impulsor.minimo)} a ${d.formato(impulsor.maximo)} · mediana ${d.formato(impulsor.mediana ?? 0)}`;

  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-start justify-between gap-2">
        <p className="text-[13px] font-medium">{d.nombre}</p>
        <span
          className={cn("shrink-0 rounded-full px-2 py-0.5 text-[11px] font-medium", CHIP[estado])}
        >
          {estado === "fuera"
            ? "Fuera del rango"
            : estado === "ajustado"
              ? "Ajustado"
              : "Calculado"}
        </span>
      </div>
      <div className="flex items-end justify-between gap-3">
        <p className="text-[22px] leading-tight font-light tracking-tight">
          {d.formato(impulsor.vigente)}
        </p>
        {impulsor.serie.length > 1 && (
          <Sparkline
            valores={impulsor.serie.map(aNumero)}
            color={p.azul}
            className="h-8 w-24 shrink-0"
          />
        )}
      </div>
      <p className="text-[11px] text-muted-foreground">
        {impulsor.ajuste
          ? `Calculado: ${d.formato(impulsor.calculado)}`
          : (rango ?? "Sin historia suficiente")}
      </p>
      {impulsor.ajuste && (
        <p className="rounded-[10px] bg-muted px-2.5 py-1.5 text-[11px] text-muted-foreground">
          «{impulsor.ajuste.justificacion}»
          <span className="block">
            {impulsor.ajuste.usuario} ·{" "}
            {new Date(impulsor.ajuste.fecha).toLocaleDateString("es-CO")}
          </span>
        </p>
      )}
      <div className="flex gap-1.5">
        <button
          type="button"
          onClick={alAjustar}
          className="inline-flex h-8 items-center gap-1.5 rounded-full border bg-card px-3 text-xs hover:bg-muted"
        >
          <SlidersHorizontal className="size-3.5" aria-hidden="true" />
          Ajustar
        </button>
        {impulsor.ajuste && (
          <button
            type="button"
            disabled={restablecer.isPending}
            onClick={() => {
              restablecer.mutate();
            }}
            className="inline-flex h-8 items-center gap-1.5 rounded-full px-3 text-xs text-muted-foreground hover:bg-muted disabled:opacity-50"
          >
            <Undo2 className="size-3.5" aria-hidden="true" />
            Restablecer
          </button>
        )}
      </div>
    </div>
  );
}

const MESES = ["E", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"];

function Temporada({ base }: { base: Base }) {
  const indices = base.indices.map(aNumero);
  const maximo = Math.max(...indices, 1);
  return (
    <div className="mt-1 flex flex-col gap-1.5 border-t pt-3">
      <p className="text-[13px] font-medium">Índices de temporada</p>
      <div className="flex h-14 items-end gap-1" aria-hidden="true">
        {indices.map((v, i) => (
          <div key={i} className="flex flex-1 flex-col items-center gap-1">
            <div
              className={cn(
                "w-full rounded-t-[3px]",
                v >= 1 ? "bg-[#2e7cf6]" : "bg-[#c9d8f6] dark:bg-[#1f3561]",
              )}
              style={{ height: `${String((v / maximo) * 40)}px` }}
            />
            <span className="text-[9px] text-muted-foreground">{MESES[i]}</span>
          </div>
        ))}
      </div>
      <p className="text-[11px] text-muted-foreground">
        {base.fuente_indices === "PROPIOS"
          ? "Calculados con la historia propia (dos años completos)"
          : "Comercio textil del hogar en Colombia, hasta completar dos años de historia propia"}
      </p>
    </div>
  );
}
