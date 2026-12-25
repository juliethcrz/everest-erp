import { ClipboardList, PackagePlus } from "lucide-react";
import { useState } from "react";

import { useComprasResumen } from "@/api/generado/compras/compras";
import { useComprasResumenPorPagar } from "@/api/generado/cuentas-por-pagar/cuentas-por-pagar";
import { useInventarioListarSedes } from "@/api/generado/inventario/inventario";
import type { OrdenSalida } from "@/api/generado/modelos";
import { ErrorDeCarga, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { pesos } from "@/lib/formato";
import { entre, useParametro } from "@/lib/parametros";
import { cn } from "@/lib/utils";
import { tienePermiso } from "@/sesion/acciones";
import { useSesion } from "@/sesion/useSesion";

import { FormularioCompra, type LineaCompra, type Modo } from "./FormularioCompra";
import { Historial } from "./Historial";
import { IndicadoresCompras } from "./IndicadoresCompras";
import { Ordenes } from "./Ordenes";
import { PorPagar } from "./PorPagar";
import { QuePedir } from "./QuePedir";

type Vista = "pedir" | "ordenes" | "compras" | "pagar";
const VISTAS: { vista: Vista; nombre: string; ayuda: string }[] = [
  {
    vista: "pedir",
    nombre: "Reposición",
    ayuda: "Referencias por reponer y cantidad sugerida según la rotación",
  },
  {
    vista: "ordenes",
    nombre: "Órdenes",
    ayuda: "Órdenes de compra por proveedor y avance de recepción",
  },
  {
    vista: "compras",
    nombre: "Compras",
    ayuda: "Compras recibidas con el costo real de cada producto",
  },
  { vista: "pagar", nombre: "Por pagar", ayuda: "Cuentas por pagar por proveedor" },
];

interface Formulario {
  modo: Modo;
  orden?: OrdenSalida;
  inicial?: { proveedorId: string; lineas: LineaCompra[] };
}

/** Pantalla 6: qué pedir, órdenes, llegadas con su flete y lo que se debe a proveedores. */
export function Compras() {
  const { usuario } = useSesion();
  const puedeComprar = tienePermiso(usuario, "compras.registrar");
  const inicial = entre(
    useParametro("vista"),
    ["pedir", "ordenes", "compras", "pagar"] as const,
    "pedir",
  );
  const [vista, setVista] = useState<Vista>(inicial);
  const [formulario, setFormulario] = useState<Formulario | null>(null);
  const sedes = useInventarioListarSedes();
  const sedeId = usuario?.sede_id ?? sedes.data?.[0]?.id ?? "";
  const resumen = useComprasResumen();
  const porPagar = useComprasResumenPorPagar({ query: { retry: false } });
  const actual = VISTAS.find((v) => v.vista === vista) ?? { vista, nombre: "", ayuda: "" };

  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-4">
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-[28px] leading-tight font-normal tracking-tight md:text-[34px] xl:text-[40px]">
            Compras
          </h1>
          <p className="mt-2 text-sm text-muted-foreground md:text-[15px]">
            {resumen.data
              ? `${pesos(resumen.data.comprado_mes)} comprados este mes · ${String(resumen.data.ordenes_abiertas)} ${resumen.data.ordenes_abiertas === 1 ? "orden por llegar" : "órdenes por llegar"}`
              : "Órdenes de compra, recepciones y cuentas por pagar."}
          </p>
        </div>
        {puedeComprar && sedeId && (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => {
                setFormulario({ modo: "directa" });
              }}
              className="inline-flex h-11 items-center gap-2 rounded-full border bg-card px-5 text-sm font-medium hover:bg-muted"
            >
              <PackagePlus className="size-4" aria-hidden="true" />
              Registrar compra
            </button>
            <button
              type="button"
              onClick={() => {
                setFormulario({ modo: "orden" });
              }}
              className="inline-flex h-11 items-center gap-2 rounded-full bg-[#0e0f11] px-5 text-sm font-medium text-white hover:opacity-90 dark:bg-white dark:text-[#0e0f11]"
            >
              <ClipboardList className="size-4" aria-hidden="true" />
              Nueva orden
            </button>
          </div>
        )}
      </div>

      {resumen.data ? (
        <IndicadoresCompras resumen={resumen.data} porPagar={porPagar.data} />
      ) : resumen.error ? (
        <Tarjeta>
          <ErrorDeCarga error={resumen.error} />
        </Tarjeta>
      ) : (
        <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4" aria-busy="true">
          {Array.from({ length: 4 }, (_, i) => (
            <div key={i} className="h-44 animate-pulse rounded-[20px] bg-card" />
          ))}
        </div>
      )}

      <Tarjeta titulo={actual.nombre} subtitulo={actual.ayuda}>
        <div
          role="tablist"
          aria-label="Vistas de compras"
          className="mt-4 flex max-w-full gap-0.5 self-start overflow-x-auto rounded-full bg-muted p-1"
        >
          {VISTAS.map((v) => (
            <button
              key={v.vista}
              type="button"
              role="tab"
              aria-selected={vista === v.vista}
              onClick={() => {
                setVista(v.vista);
              }}
              className={cn(
                "h-9 shrink-0 rounded-full px-4 text-[13px] whitespace-nowrap text-muted-foreground",
                vista === v.vista && "bg-card font-medium text-foreground shadow-1",
              )}
            >
              {v.nombre}
            </button>
          ))}
        </div>
        <div role="tabpanel" aria-label={actual.nombre}>
          {vista === "pedir" && sedeId && (
            <QuePedir
              sedeId={sedeId}
              alPedir={
                puedeComprar
                  ? (proveedorId, lineas) => {
                      setFormulario({ modo: "orden", inicial: { proveedorId, lineas } });
                    }
                  : undefined
              }
            />
          )}
          {vista === "ordenes" && (
            <Ordenes
              puedeGestionar={puedeComprar}
              alRecibir={
                puedeComprar
                  ? (orden) => {
                      setFormulario({ modo: "recepcion", orden });
                    }
                  : undefined
              }
            />
          )}
          {vista === "compras" && (
            <Historial puedeAnular={tienePermiso(usuario, "compras.anular")} />
          )}
          {vista === "pagar" && <PorPagar puedePagar={tienePermiso(usuario, "compras.pagar")} />}
        </div>
      </Tarjeta>

      {formulario && sedeId && (
        <FormularioCompra
          {...formulario}
          sedeId={sedeId}
          alCerrar={() => {
            setFormulario(null);
          }}
        />
      )}
    </div>
  );
}
