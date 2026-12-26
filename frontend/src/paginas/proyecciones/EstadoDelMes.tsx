import { FileDown, X } from "lucide-react";
import { Dialog } from "radix-ui";
import type { ReactNode } from "react";
import { toast } from "sonner";

import type { EstadoDeResultados, SeccionGasto } from "@/api/generado/modelos";
import { getReportesGenerarUrl } from "@/api/generado/reportes/reportes";
import { abrirArchivo } from "@/lib/archivos";
import { aNumero, nombreDelMes, porcentaje } from "@/lib/formato";
import { cn } from "@/lib/utils";
import { tienePermiso } from "@/sesion/acciones";
import { useSesion } from "@/sesion/useSesion";

import { SECCION, contable } from "./textos";

const ULTIMO_DIA = (mes: string) =>
  new Date(Number(mes.slice(0, 4)), Number(mes.slice(5, 7)), 0).getDate();

type Tono = "titulo" | "resta" | "subtotal" | "total";

function Fila({
  concepto,
  valor,
  base,
  tono,
  sangria = false,
  restar = false,
}: {
  concepto: ReactNode;
  valor: string | number;
  base: number;
  tono?: Tono;
  sangria?: boolean;
  restar?: boolean;
}) {
  const v = aNumero(valor);
  return (
    <tr
      className={cn(
        "[&>td]:px-5 [&>td]:py-2 md:[&>td]:px-7",
        tono === "titulo" &&
          "bg-[#eef4fe] font-medium text-[#2563d9] dark:bg-[#2563d9]/15 dark:text-[#9bb8f0]",
        tono === "resta" &&
          "bg-[#fdf0f0] font-medium text-[#b42f2f] dark:bg-[#c23030]/15 dark:text-[#f19a9a]",
        tono === "subtotal" &&
          "bg-[#eef8f2] font-medium text-[#1f7a45] dark:bg-[#1f7a45]/15 dark:text-[#7fd6a4]",
        tono === "total" && "bg-[#0f2347] text-[15px] font-medium text-white",
        tono && tono !== "total" && "text-[14px]",
        !tono && "text-[13px]",
      )}
    >
      <td className={cn(sangria && "pl-9! md:pl-11!", !tono && sangria && "text-muted-foreground")}>
        {concepto}
      </td>
      <td className="text-right whitespace-nowrap">{contable(v, restar)}</td>
      <td
        className={cn(
          "w-16 text-right text-[11px] whitespace-nowrap max-sm:hidden",
          tono === "total" ? "text-white/80" : "text-muted-foreground",
        )}
      >
        {base ? porcentaje((Math.abs(v) / base) * 100) : ""}
      </td>
    </tr>
  );
}

/** El estado de resultados de un mes, como lo presenta un contador. */
export function EstadoDelMes({
  estado: e,
  alCerrar,
}: {
  estado: EstadoDeResultados;
  alCerrar: () => void;
}) {
  const { usuario } = useSesion();
  const anual = e.mes.length === 4;
  const netos = aNumero(e.ingresos_netos);
  const brutos = aNumero(e.ingresos_brutos);
  const periodo = anual
    ? `Del 1 de enero de ${e.mes} a la fecha`
    : `Del 1 al ${String(ULTIMO_DIA(e.mes))} de ${nombreDelMes(`${e.mes}-01`)} de ${e.mes.slice(0, 4)}`;
  const gastos = (s: SeccionGasto) => e.gastos_por_categoria.filter((g) => g.seccion === s);
  const seccion = (s: SeccionGasto, valor: string, titulo: string) => (
    <>
      <Fila concepto={`(−) ${titulo}`} valor={valor} base={netos} tono="resta" restar />
      {gastos(s).map((g) => (
        <Fila
          key={g.categoria}
          concepto={g.categoria}
          valor={g.valor}
          base={netos}
          sangria
          restar
        />
      ))}
    </>
  );

  return (
    <Dialog.Root
      open
      onOpenChange={(a) => {
        if (!a) alCerrar();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-foreground/40" />
        <Dialog.Content className="fixed top-1/2 left-1/2 z-50 flex max-h-[92vh] w-[min(96vw,720px)] -translate-x-1/2 -translate-y-1/2 flex-col overflow-hidden rounded-[20px] bg-card shadow-3">
          <header className="relative bg-[#0f2347] px-5 py-5 text-white md:px-7">
            <p className="text-[11px] tracking-wide text-white/70 uppercase">
              Everest · Estado de resultados
            </p>
            <Dialog.Title className="mt-1 text-xl font-medium capitalize">
              {anual ? `Año ${e.mes}` : `${nombreDelMes(`${e.mes}-01`)} ${e.mes.slice(0, 4)}`}
            </Dialog.Title>
            <Dialog.Description className="mt-1 text-[13px] text-white/80">
              {periodo} · {e.numero_ventas} ventas · {e.clientes} clientes · cifras en pesos
              colombianos, sin IVA
            </Dialog.Description>
            <Dialog.Close
              aria-label="Cerrar"
              className="absolute top-4 right-4 inline-flex size-9 items-center justify-center rounded-full bg-white/10 hover:bg-white/20"
            >
              <X className="size-4" aria-hidden="true" />
            </Dialog.Close>
          </header>
          <div className="min-h-0 flex-1 overflow-y-auto">
            {e.en_curso && (
              <p className="bg-[#fdf3e1] px-5 py-2 text-xs text-[#7a4a0a] md:px-7 dark:bg-[#a25e0b]/15 dark:text-[#f4c983]">
                Período en curso: cifras parciales hasta hoy.
              </p>
            )}
            <table className="w-full border-collapse [&_tr]:border-b">
              <tbody>
                <Fila
                  concepto="Ingresos de actividades ordinarias"
                  valor={brutos}
                  base={brutos}
                  tono="titulo"
                />
                <Fila
                  concepto="Ventas de contado"
                  valor={e.ventas_de_contado}
                  base={brutos}
                  sangria
                />
                <Fila
                  concepto="Ventas a crédito"
                  valor={e.ventas_a_credito}
                  base={brutos}
                  sangria
                />
                <Fila
                  concepto="(−) Devoluciones en ventas"
                  valor={e.devoluciones}
                  base={brutos}
                  sangria
                  restar
                />
                <Fila
                  concepto="(−) Descuentos comerciales"
                  valor={e.descuentos}
                  base={brutos}
                  sangria
                  restar
                />
                <Fila concepto="= Ingresos netos" valor={netos} base={netos} tono="subtotal" />
                <Fila
                  concepto="(−) Costo de ventas (PEPS, con flete)"
                  valor={e.costo_de_ventas}
                  base={netos}
                  tono="resta"
                  restar
                />
                <Fila
                  concepto="= Utilidad bruta"
                  valor={e.utilidad_bruta}
                  base={netos}
                  tono="subtotal"
                />
                {seccion(
                  "ADMINISTRACION",
                  e.gastos_de_administracion,
                  "Gastos operacionales de administración",
                )}
                {seccion("VENTAS", e.gastos_de_ventas, "Gastos operacionales de ventas")}
                <Fila
                  concepto="= Utilidad operacional"
                  valor={e.utilidad_operacional}
                  base={netos}
                  tono="subtotal"
                />
                {aNumero(e.gastos_financieros) !== 0 &&
                  seccion("FINANCIEROS", e.gastos_financieros, SECCION.FINANCIEROS)}
                {aNumero(e.otros_gastos) !== 0 &&
                  seccion("OTROS", e.otros_gastos, "Otros gastos no operacionales")}
                <Fila
                  concepto="= Utilidad antes de impuestos"
                  valor={e.utilidad_antes_de_impuestos}
                  base={netos}
                  tono="total"
                />
              </tbody>
            </table>
            <dl className="grid grid-cols-2 gap-2 px-5 py-4 text-[13px] md:px-7">
              {[
                ["Cuentas por cobrar al cierre", e.por_cobrar_al_cierre],
                ["Cuentas por pagar al cierre", e.por_pagar_al_cierre],
              ].map(([t, v]) => (
                <div key={t} className="rounded-[12px] bg-muted px-3 py-2">
                  <dt className="text-[11px] text-muted-foreground">{t}</dt>
                  <dd className="mt-0.5 font-medium">{contable(v ?? 0)}</dd>
                </div>
              ))}
            </dl>
            <p className="px-5 pb-4 text-[11px] text-muted-foreground md:px-7">
              Presentación por función según la NIIF para las Pymes (sección 5). Las devoluciones
              restan en el mes en que ocurren. No incluye la provisión del impuesto de renta.
            </p>
          </div>
          {!anual && tienePermiso(usuario, "reportes.generar") && (
            <footer className="flex justify-end gap-2 border-t px-5 py-4 md:px-7">
              <button
                type="button"
                onClick={() => {
                  abrirArchivo(
                    getReportesGenerarUrl("estado-de-resultados", { mes: e.mes, formato: "PDF" }),
                  ).catch(() => {
                    toast.error("No fue posible generar el PDF");
                  });
                }}
                className="inline-flex h-10 items-center gap-2 rounded-full border bg-card px-4 text-sm hover:bg-muted"
              >
                <FileDown className="size-4" aria-hidden="true" />
                Descargar PDF
              </button>
            </footer>
          )}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
