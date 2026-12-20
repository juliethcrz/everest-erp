import { CircleDollarSign, Percent, Target, Users, Wallet, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import type { MesCaja, MesVentas, Resumen } from "@/api/generado/modelos";
import { Sparkline } from "@/componentes/graficas/Sparkline";
import { aNumero, pesos, pesosCortos, porcentaje } from "@/lib/formato";
import { cn } from "@/lib/utils";

import { acumular } from "./calculos";

const TONOS = {
  azul: {
    icono: "bg-[#e8effd] text-[#2e7cf6]",
    barra: "bg-[#2e7cf6]",
    linea: "#2e7cf6",
  },
  rojo: {
    icono: "bg-[#fdecec] text-[#d93a3a]",
    barra: "bg-[#e0524f]",
    linea: "#e0524f",
  },
  verde: {
    icono: "bg-[#e6f5ec] text-[#1f9d55]",
    barra: "bg-[#3dbe8b]",
    linea: "#3dbe8b",
  },
  ambar: {
    icono: "bg-[#fdf3e1] text-[#b7791f]",
    barra: "bg-[#f2b544]",
    linea: "#f2b544",
  },
  turquesa: {
    icono: "bg-[#e3f4f3] text-[#1f8a84]",
    barra: "bg-[#2ba8a0]",
    linea: "#2ba8a0",
  },
} as const;

const CHIP = {
  bueno: "bg-[#e6f5ec] text-[#1f7a45]",
  malo: "bg-[#fdecec] text-[#c23030]",
  neutro: "bg-muted text-foreground",
} as const;

interface PropsIndicador {
  titulo: string;
  Icono: LucideIcon;
  tono: keyof typeof TONOS;
  valor: ReactNode;
  valorMalo?: boolean;
  chip?: { texto: string; tipo: keyof typeof CHIP };
  nota?: string;
  serie?: number[];
  centro?: ReactNode;
  pie: { izquierda: string; derecha?: string; derechaMala?: boolean };
  avance: number;
}

function Indicador({
  titulo,
  Icono,
  tono,
  valor,
  valorMalo,
  chip,
  nota,
  serie,
  centro,
  pie,
  avance,
}: PropsIndicador) {
  const t = TONOS[tono];
  return (
    <section className="flex min-w-0 flex-col rounded-[20px] tarjeta bg-card p-3.5 md:p-3.5 xl:p-[18px]">
      <div className="flex min-h-[30px] items-center justify-between gap-1.5">
        <h2 className="text-[13px] leading-tight font-medium md:text-xs xl:text-[13px]">
          {titulo}
        </h2>
        <span
          aria-hidden="true"
          className={cn(
            "flex size-[30px] shrink-0 items-center justify-center rounded-[10px] md:hidden xl:flex",
            t.icono,
          )}
        >
          <Icono className="size-4" />
        </span>
      </div>
      <p
        className={cn(
          "mt-1.5 text-[22px] leading-tight font-light tracking-tight whitespace-nowrap xl:text-[30px]",
          valorMalo && "text-[#c23030] dark:text-destructive",
        )}
      >
        {valor}
      </p>
      <p className="mt-2 truncate text-[11px] text-muted-foreground">
        {chip && (
          <span className={cn("rounded-full px-[7px] py-0.5 font-medium", CHIP[chip.tipo])}>
            {chip.texto}
          </span>
        )}
        {nota && <>&nbsp; {nota}</>}
      </p>
      <div className="mt-3 flex flex-1 items-end">
        {centro ??
          (serie && serie.length > 1 ? (
            <Sparkline valores={serie} color={t.linea} className="xl:h-11" />
          ) : null)}
      </div>
      <div className="mt-2.5 flex justify-between gap-1.5 text-[11px] whitespace-nowrap text-muted-foreground">
        <span className="truncate">{pie.izquierda}</span>
        {pie.derecha && (
          <span
            className={cn(
              "font-medium text-foreground",
              pie.derechaMala && "text-[#c23030] dark:text-destructive",
            )}
          >
            {pie.derecha}
          </span>
        )}
      </div>
      <div className="mt-1.5 h-1.5 rounded-full bg-muted" aria-hidden="true">
        <div
          className={cn("h-1.5 rounded-full", t.barra)}
          style={{ width: `${String(Math.min(100, Math.max(0, avance)))}%` }}
        />
      </div>
    </section>
  );
}

function Cifra({ valor }: { valor: string | number }) {
  // El signo pesos más pequeño y gris, como en el diseño
  const texto = pesos(valor);
  const negativo = texto.startsWith("−");
  return (
    <>
      <span className="text-[0.6em] opacity-70">{negativo ? "−$" : "$"}</span>
      {texto.replace(/^−?\$/, "")}
    </>
  );
}

function variacion(valor: string | null): PropsIndicador["chip"] {
  if (valor === null) return undefined;
  const n = aNumero(valor);
  return {
    texto: `${n >= 0 ? "↑" : "↓"} ${porcentaje(Math.abs(n), 0)}`,
    tipo: n >= 0 ? "bueno" : "malo",
  };
}

interface Props {
  resumen: Resumen;
  historial: MesVentas[] | undefined;
  flujo: MesCaja[] | undefined;
}

/** Los cinco indicadores de arriba: en una fila en computador y tablet, en dos columnas en celular. */
export function Indicadores({ resumen, historial, flujo }: Props) {
  const { ventas, caja, margen, cartera, meta } = resumen;
  const neto = aNumero(caja.neto);
  const pendiente = aNumero(cartera.pendiente);
  const enMora = aNumero(cartera.en_mora);

  const serieAcumulada = acumular(ventas.serie.map((p) => aNumero(p.valor)));

  return (
    <div className="grid grid-cols-2 gap-2.5 md:grid-cols-5 xl:gap-3.5">
      <Indicador
        titulo="Ventas"
        Icono={CircleDollarSign}
        tono="azul"
        valor={<Cifra valor={ventas.total} />}
        chip={variacion(ventas.variacion_pct)}
        nota={
          ventas.variacion_pct === null ? `${String(ventas.numero_ventas)} ventas` : "vs anterior"
        }
        serie={ventas.serie.map((p) => aNumero(p.valor))}
        pie={{
          izquierda: `Meta ${pesosCortos(meta.meta)}`,
          derecha: porcentaje(meta.avance_pct, 0),
        }}
        avance={aNumero(meta.avance_pct)}
      />
      <Indicador
        titulo="Flujo de caja"
        Icono={Wallet}
        tono="rojo"
        valor={<Cifra valor={caja.neto} />}
        valorMalo={neto < 0}
        chip={neto < 0 ? { texto: "En rojo", tipo: "malo" } : { texto: "A favor", tipo: "bueno" }}
        nota="neto"
        serie={flujo?.map((m) => aNumero(m.neto))}
        pie={{ izquierda: `Entró ${pesosCortos(caja.entro)} · salió ${pesosCortos(caja.salio)}` }}
        avance={aNumero(caja.salio) > 0 ? (aNumero(caja.entro) / aNumero(caja.salio)) * 100 : 100}
      />
      {margen ? (
        <Indicador
          titulo="Margen bruto"
          Icono={Percent}
          tono="verde"
          valor={porcentaje(margen.margen_pct)}
          chip={{
            texto: `${aNumero(margen.diferencia_pts) >= 0 ? "↑" : "↓"} ${porcentaje(Math.abs(aNumero(margen.diferencia_pts))).replace("%", " pts")}`,
            tipo: aNumero(margen.diferencia_pts) >= 0 ? "bueno" : "malo",
          }}
          nota={aNumero(margen.diferencia_pts) >= 0 ? "sobre objetivo" : "bajo objetivo"}
          serie={historial?.flatMap((m) => (m.margen_pct === null ? [] : [aNumero(m.margen_pct)]))}
          pie={{
            izquierda: `Objetivo ${porcentaje(margen.objetivo_pct, 0)}`,
            derecha: porcentaje(
              (aNumero(margen.margen_pct) / (aNumero(margen.objetivo_pct) || 1)) * 100,
              0,
            ),
          }}
          avance={(aNumero(margen.margen_pct) / (aNumero(margen.objetivo_pct) || 1)) * 100}
        />
      ) : (
        <Indicador
          titulo="Margen bruto"
          Icono={Percent}
          tono="verde"
          valor="—"
          nota="Requiere el permiso de ver costos"
          pie={{ izquierda: "Sin acceso" }}
          avance={0}
        />
      )}
      <Indicador
        titulo="Cartera"
        Icono={Users}
        tono="ambar"
        valor={<Cifra valor={cartera.pendiente} />}
        chip={{ texto: `${String(cartera.cuentas_activas)} cuentas`, tipo: "neutro" }}
        nota="activas"
        centro={
          <dl className="w-full space-y-1 text-[11px]">
            <div className="flex justify-between gap-2">
              <dt className="text-muted-foreground">Al día</dt>
              <dd>{pesosCortos(pendiente - enMora)}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-muted-foreground">En mora</dt>
              <dd className="text-[#c23030] dark:text-destructive">{pesosCortos(enMora)}</dd>
            </div>
          </dl>
        }
        pie={{
          izquierda: `${String(cartera.cuentas_vencidas)} vencidas`,
          derecha: `${pesosCortos(enMora)} mora`,
          derechaMala: enMora > 0,
        }}
        avance={pendiente > 0 ? (enMora / pendiente) * 100 : 0}
      />
      <ParaNoPerder resumen={resumen} serie={serieAcumulada} />
    </div>
  );
}

function ParaNoPerder({ resumen, serie }: { resumen: Resumen; serie: number[] }) {
  const pnp = resumen.para_no_perder;
  const comun = { titulo: "Para no perder", Icono: Target, tono: "turquesa" as const };
  if (!pnp || pnp.punto_de_equilibrio === null) {
    return (
      <div className="col-span-2 grid md:col-span-1">
        <Indicador
          {...comun}
          valor="—"
          nota={pnp ? "Registra los gastos fijos" : "Requiere ver costos"}
          pie={{ izquierda: "Punto de equilibrio" }}
          avance={0}
        />
      </div>
    );
  }
  const falta = aNumero(pnp.falta);
  return (
    <div className="col-span-2 grid md:col-span-1">
      <Indicador
        {...comun}
        valor={falta > 0 ? <Cifra valor={falta} /> : "Cubierto"}
        chip={
          pnp.ventas_que_faltan
            ? { texto: `≈ ${String(pnp.ventas_que_faltan)} ventas`, tipo: "neutro" }
            : undefined
        }
        nota={`${String(resumen.meta.dias_restantes)} días`}
        serie={serie}
        pie={{ izquierda: "Equilibrio", derecha: `${porcentaje(pnp.cubierto_pct, 0)} cubierto` }}
        avance={aNumero(pnp.cubierto_pct)}
      />
    </div>
  );
}
