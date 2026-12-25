import { Link } from "@tanstack/react-router";
import { CalendarClock, CircleAlert, Percent, UserPlus } from "lucide-react";
import { useMemo } from "react";

import type { PanoramaVentas } from "@/api/generado/modelos";
import { Dona } from "@/componentes/graficas/Dona";
import { Grafica, type OpcionesGrafica } from "@/componentes/graficas/Grafica";
import {
  Cuerpo,
  EnlacePildora,
  Leyenda,
  Mosaicos,
  SinDatos,
  Tarjeta,
} from "@/componentes/tarjetas/Tarjeta";
import { iniciales } from "@/lib/texto";
import { aNumero, pesos, pesosCortos, porcentaje } from "@/lib/formato";
import { paleta } from "@/lib/paleta";
import { useTema } from "@/lib/tema";
import { cn } from "@/lib/utils";

import { nombreDelMedio } from "./textos";

type P = { panorama: PanoramaVentas; className?: string };

/** Barras por día: oscuras las que alcanzan la meta diaria, claras las que no. */
export function VentasPorDia({ panorama, className }: P) {
  const p = paleta(useTema());
  const meta = aNumero(panorama.mes.meta_diaria);
  const dias = panorama.por_dia;
  const opciones = useMemo<OpcionesGrafica>(() => {
    const ejes = { color: p.texto, fontSize: 11, fontFamily: "Inter Variable, sans-serif" };
    return {
      grid: { left: 48, right: 8, top: 24, bottom: 24 },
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
        axisLabel: ejes,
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
          barMaxWidth: 18,
          data: dias.map((d) => ({
            value: aNumero(d.total),
            itemStyle: {
              color: aNumero(d.total) >= meta ? p.azul : p.azulSuave,
              borderRadius: [5, 5, 0, 0],
            },
          })),
          markLine: {
            symbol: "none",
            lineStyle: { color: p.marino, type: "dashed", width: 1.5 },
            label: {
              formatter: `Meta ${pesosCortos(meta)}`,
              color: p.marino,
              fontSize: 11,
              position: "insideEndTop",
            },
            data: [{ yAxis: meta }],
          },
        },
      ],
    };
  }, [dias, meta, p]);
  const valores = dias.map((d) => aNumero(d.total));
  const conVentas = valores.filter((v) => v > 0);
  const mejor = dias[valores.indexOf(Math.max(...valores))];
  return (
    <Tarjeta
      titulo="Ventas por día"
      subtitulo="Las barras oscuras indican días con meta diaria cumplida"
      className={className}
    >
      {conVentas.length === 0 || !mejor ? (
        <SinDatos>Sin ventas en el mes seleccionado.</SinDatos>
      ) : (
        <Cuerpo>
          <Leyenda
            items={[
              { color: p.azul, texto: "Meta cumplida" },
              { color: p.azulSuave, texto: "Por debajo de la meta" },
            ]}
          />
          <Grafica
            opciones={opciones}
            etiqueta="Ventas de cada día del mes frente a la meta diaria"
            className="min-h-56 flex-1"
          />
          <Mosaicos
            items={[
              {
                titulo: "Mejor día",
                valor: `${String(Number(mejor.dia.slice(8, 10)))} · ${pesosCortos(mejor.total)}`,
              },
              {
                titulo: "Promedio",
                valor: pesosCortos(conVentas.reduce((a, b) => a + b, 0) / conVentas.length),
              },
              {
                titulo: "Días en meta",
                valor: `${String(valores.filter((v) => v >= meta).length)} de ${String(dias.length)}`,
              },
            ]}
          />
        </Cuerpo>
      )}
    </Tarjeta>
  );
}

export function MediosDePago({ panorama, className }: P) {
  const p = paleta(useTema());
  const colores = [p.marino, p.azul, p.ambar, p.turquesa, p.violeta, p.verde];
  const partes = panorama.medios.map((m, i) => ({
    nombre: nombreDelMedio(m.medio),
    valor: aNumero(m.valor),
    pct: m.participacion_pct,
    color:
      m.medio === "CREDITO" ? p.ambar : (colores.filter((c) => c !== p.ambar)[i % 5] ?? p.gris),
  }));
  return (
    <Tarjeta
      titulo="Medios de pago"
      subtitulo="Recaudo del mes por medio de pago"
      className={className}
    >
      {partes.length === 0 ? (
        <SinDatos>Sin ventas en el mes seleccionado.</SinDatos>
      ) : (
        <div className="mt-4 flex flex-1 flex-wrap items-center justify-center gap-6">
          <Dona
            partes={partes}
            centro={String(panorama.mes.numero_ventas)}
            debajo="ventas"
            etiqueta={partes.map((x) => `${x.nombre} ${porcentaje(x.pct, 0)}`).join(", ")}
          />
          <ul className="min-w-[200px] flex-1 text-[13px]">
            {partes.map((x) => (
              <li key={x.nombre} className="flex items-center gap-2.5 border-t py-2.5">
                <span className="size-2.5 shrink-0 rounded-[3px]" style={{ background: x.color }} />
                {x.nombre}
                <span className="ml-auto text-muted-foreground">{pesosCortos(x.valor)}</span>
                <span className="w-11 text-right font-medium">{porcentaje(x.pct, 0)}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Tarjeta>
  );
}

const FONDOS = ["bg-[#13254a]", "bg-[#2563d9]", "bg-[#1f7a72]", "bg-[#a25e0b]", "bg-[#6b4fd8]"];

export function MejoresClientes({ panorama, className }: P) {
  return (
    <Tarjeta
      titulo="Mejores clientes del mes"
      subtitulo="Por valor comprado"
      accion={<EnlacePildora to="/clientes">Clientes</EnlacePildora>}
      className={className}
    >
      {panorama.mejores_clientes.length === 0 ? (
        <SinDatos>Sin compras en el mes.</SinDatos>
      ) : (
        <ul className="mt-3 flex flex-1 flex-col justify-between">
          {panorama.mejores_clientes.map((c, i) => (
            <li key={c.cliente_id} className="flex items-center gap-3 border-t py-2.5">
              <span
                aria-hidden="true"
                className={cn(
                  "flex size-[34px] shrink-0 items-center justify-center rounded-full text-xs font-semibold text-white",
                  FONDOS[i % FONDOS.length],
                )}
              >
                {iniciales(c.nombre)}
              </span>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-[13px] font-medium">{c.nombre}</span>
                <span className="block text-xs text-muted-foreground">
                  {c.compras === 1 ? "1 compra" : `${String(c.compras)} compras`} este mes
                </span>
              </span>
              <span className="text-[15px]">{pesos(c.total)}</span>
            </li>
          ))}
        </ul>
      )}
    </Tarjeta>
  );
}

const ICONOS: Record<string, { Icono: typeof CircleAlert; clase: string } | undefined> = {
  por_vencer: { Icono: CalendarClock, clase: "bg-[#fdf3e1] text-[#b7791f]" },
  vencidas: { Icono: CircleAlert, clase: "bg-[#fdecec] text-[#d93a3a]" },
  descuento_alto: { Icono: Percent, clase: "bg-[#e8effd] text-[#2e7cf6]" },
  clientes_nuevos: { Icono: UserPlus, clase: "bg-[#e6f5ec] text-[#1f9d55]" },
};

const ICONO_POR_DEFECTO = { Icono: CircleAlert, clase: "bg-[#fdecec] text-[#d93a3a]" };

export function RequiereAtencion({ panorama, className }: P) {
  return (
    <Tarjeta
      titulo="Requiere atención"
      subtitulo="Asuntos pendientes de gestión"
      className={className}
    >
      {panorama.avisos.length === 0 ? (
        <SinDatos>Sin asuntos pendientes en ventas.</SinDatos>
      ) : (
        <ul className="mt-2.5 flex flex-1 flex-col justify-between">
          {panorama.avisos.map((a) => {
            const { Icono, clase } = ICONOS[a.tipo] ?? ICONO_POR_DEFECTO;
            return (
              <li key={a.tipo} className="flex items-start gap-3 border-t py-3">
                <span
                  aria-hidden="true"
                  className={cn(
                    "flex size-[34px] shrink-0 items-center justify-center rounded-[10px]",
                    clase,
                  )}
                >
                  <Icono className="size-4" />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-[13px] font-medium">{a.titulo}</span>
                  <span className="mt-0.5 block text-xs text-muted-foreground">{a.detalle}</span>
                </span>
                <Link
                  to={a.enlace}
                  className="shrink-0 rounded-full bg-muted px-3 py-1.5 text-xs capitalize hover:bg-secondary"
                >
                  {a.accion}
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </Tarjeta>
  );
}
