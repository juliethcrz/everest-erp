import { SlidersHorizontal } from "lucide-react";
import { useState } from "react";

import { useCatalogoListarCategorias } from "@/api/generado/catalogo/catalogo";
import {
  useInventarioListarSedes,
  useInventarioPanoramaDeInventario,
  useInventarioProductosEnBodega,
} from "@/api/generado/inventario/inventario";
import type { ProductoEnBodega } from "@/api/generado/modelos";
import { ErrorDeCarga, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { entre, useParametro } from "@/lib/parametros";
import { useDemorado } from "@/lib/useDemorado";
import { tienePermiso } from "@/sesion/acciones";
import { useSesion } from "@/sesion/useSesion";

import { PorCategoria, PorReponer } from "./Abajo";
import { AjusteInventario } from "./AjusteInventario";
import { type Filtros, Existencias } from "./Existencias";
import { IndicadoresInventario } from "./IndicadoresInventario";

const POR_PAGINA = 10;

/** Pantalla 4: lo que hay en bodega, su estado, de qué lote sale y los ajustes. */
export function Inventario() {
  const { usuario } = useSesion();
  const puedeAjustar = tienePermiso(usuario, "inventario.ajustar");
  const buscarInicial = useParametro("buscar") ?? "";
  const estado = entre(
    useParametro("estado"),
    ["", "DISPONIBLE", "BAJO", "AGOTADO", "SIN_VENTAS"] as const,
    "",
  );
  const [filtros, setFiltros] = useState<Filtros>({
    buscar: buscarInicial.slice(0, 60),
    categoria: "",
    filtro: estado,
    pagina: 0,
  });
  const [ajuste, setAjuste] = useState<{ producto: ProductoEnBodega | null } | null>(null);
  const [sedeElegida, setSedeElegida] = useState<string | null>(null);

  const sedes = useInventarioListarSedes();
  const sedeId = sedeElegida ?? usuario?.sede_id ?? sedes.data?.[0]?.id ?? "";
  const sede = sedes.data?.find((s) => s.id === sedeId);
  const categorias = useCatalogoListarCategorias({ query: { retry: false } });
  const buscar = useDemorado(filtros.buscar.trim());

  const panorama = useInventarioPanoramaDeInventario(
    { sede_id: sedeId },
    { query: { enabled: sedeId !== "", placeholderData: (p) => p } },
  );
  const productos = useInventarioProductosEnBodega(
    {
      sede_id: sedeId,
      ...(buscar && { buscar }),
      ...(filtros.filtro && { filtro: filtros.filtro }),
      ...(filtros.categoria && { categoria_id: filtros.categoria }),
      limite: POR_PAGINA,
      desplazamiento: filtros.pagina * POR_PAGINA,
    },
    { query: { enabled: sedeId !== "", placeholderData: (p) => p } },
  );
  const alAjustar = puedeAjustar
    ? (p: ProductoEnBodega) => {
        setAjuste({ producto: p });
      }
    : undefined;

  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-4">
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-[28px] leading-tight font-normal tracking-tight md:text-[34px] xl:text-[40px]">
            Inventario
          </h1>
          <p className="mt-2 flex flex-wrap items-center gap-x-1.5 text-sm text-muted-foreground md:text-[15px]">
            {!usuario?.sede_id && (sedes.data?.length ?? 0) > 1 ? (
              <label>
                <span className="sr-only">Sede</span>
                <select
                  value={sedeId}
                  onChange={(e) => {
                    setSedeElegida(e.target.value);
                    setFiltros((f) => ({ ...f, pagina: 0 }));
                  }}
                  className="rounded-full border bg-card px-3 py-1 text-foreground"
                >
                  {sedes.data?.map((s) => (
                    <option key={s.id} value={s.id}>
                      Sede {s.nombre}
                    </option>
                  ))}
                </select>
              </label>
            ) : (
              <span>Sede {sede?.nombre ?? "…"}</span>
            )}
            {panorama.data && (
              <>
                <span aria-hidden="true">·</span>
                <span>
                  {panorama.data.referencias} referencias ·{" "}
                  {panorama.data.unidades.toLocaleString("es-CO")} unidades
                </span>
              </>
            )}
          </p>
        </div>
        {puedeAjustar && (
          <button
            type="button"
            onClick={() => {
              setAjuste({ producto: null });
            }}
            className="inline-flex h-11 items-center justify-center gap-2 self-start rounded-full bg-[#0e0f11] px-5 text-sm font-medium text-white hover:opacity-90 md:self-auto dark:bg-white dark:text-[#0e0f11]"
          >
            <SlidersHorizontal className="size-4" aria-hidden="true" />
            Ajustar inventario
          </button>
        )}
      </div>

      {panorama.data ? (
        <IndicadoresInventario panorama={panorama.data} />
      ) : panorama.error ? (
        <Tarjeta>
          <ErrorDeCarga error={panorama.error} />
        </Tarjeta>
      ) : (
        <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4" aria-busy="true">
          {Array.from({ length: 4 }, (_, i) => (
            <div key={i} className="h-44 animate-pulse rounded-[20px] bg-card" />
          ))}
        </div>
      )}

      <Existencias
        sedeId={sedeId}
        filtros={filtros}
        alCambiar={(c) => {
          setFiltros((f) => ({ ...f, ...c }));
        }}
        categorias={categorias.data ?? []}
        datos={productos.data}
        porPagina={POR_PAGINA}
        cargando={productos.isPending}
        error={productos.error}
        alAjustar={alAjustar}
      />

      {panorama.data && (
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 md:gap-3.5 xl:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] xl:gap-4">
          <PorCategoria panorama={panorama.data} />
          <PorReponer
            panorama={panorama.data}
            puedeComprar={tienePermiso(usuario, "compras.registrar")}
          />
        </div>
      )}

      {ajuste && sedeId && (
        <AjusteInventario
          sedeId={sedeId}
          inicial={ajuste.producto}
          alCerrar={() => {
            setAjuste(null);
          }}
        />
      )}
    </div>
  );
}
