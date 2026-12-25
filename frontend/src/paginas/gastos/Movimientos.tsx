import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Ban, Search } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import {
  gastosAnularGasto,
  useGastosListarCategorias,
  useGastosListarGastos,
} from "@/api/generado/gastos/gastos";
import type { GastoSalida } from "@/api/generado/modelos";
import { Cargando, ErrorDeCarga, SinDatos } from "@/componentes/tarjetas/Tarjeta";
import { pesos } from "@/lib/formato";
import { useDemorado } from "@/lib/useDemorado";
import { cn } from "@/lib/utils";

import { Motivo } from "../compras/Motivo";
import { fecha } from "../compras/textos";
import { nombreDelMedio } from "../ventas/textos";

const POR_PAGINA = 10;
const FILTRO =
  "h-10 rounded-full border bg-card px-3.5 text-[13px] outline-none focus-visible:border-primary";
const CHIP_FIJO = "bg-[#f1ecfe] text-[#6b4fd8] dark:bg-[#6b4fd8]/25 dark:text-[#c3b5f7]";
const CHIP_ANULADO = "bg-[#fdecec] text-[#c23030] dark:bg-[#c23030]/25 dark:text-[#f19a9a]";

/** Cada gasto del mes, con búsqueda, filtro y anulación con motivo. */
export function Movimientos({ mes, puedeAnular }: { mes: string; puedeAnular: boolean }) {
  const [buscar, setBuscar] = useState("");
  const [categoria, setCategoria] = useState("");
  const [soloFijos, setSoloFijos] = useState(false);
  const [pagina, setPagina] = useState(0);
  const [anulando, setAnulando] = useState<GastoSalida | null>(null);
  const termino = useDemorado(buscar.trim());
  const categorias = useGastosListarCategorias();
  const gastos = useGastosListarGastos(
    {
      mes,
      ...(termino && { buscar: termino }),
      ...(categoria && { categoria_id: categoria }),
      ...(soloFijos && { solo_fijos: true }),
      limite: POR_PAGINA,
      desplazamiento: pagina * POR_PAGINA,
    },
    { query: { placeholderData: (p) => p } },
  );
  const consultas = useQueryClient();
  const anular = useMutation({
    mutationFn: ({ id, motivo }: { id: string; motivo: string }) =>
      gastosAnularGasto(id, { motivo }),
    onSuccess: (g) => {
      toast.success(`Gasto ${g.numero} anulado`);
      void consultas.invalidateQueries();
      setAnulando(null);
    },
    onError: (e) => {
      toast.error(e instanceof ErrorApi ? e.message : "No fue posible anular el gasto");
    },
  });
  const total = gastos.data?.total ?? 0;
  const paginas = Math.max(1, Math.ceil(total / POR_PAGINA));
  const elementos = gastos.data?.elementos ?? [];
  const reiniciar = () => {
    setPagina(0);
  };

  const botonAnular = (g: GastoSalida) =>
    puedeAnular && g.estado === "REGISTRADO" ? (
      <button
        type="button"
        aria-label={`Anular el gasto ${g.numero}`}
        title="Anular"
        onClick={() => {
          setAnulando(g);
        }}
        className="inline-flex size-8 items-center justify-center rounded-full text-muted-foreground hover:bg-[#fdecec] hover:text-[#c23030] dark:hover:bg-[#c23030]/20"
      >
        <Ban className="size-4" aria-hidden="true" />
      </button>
    ) : null;

  const etiquetas = (g: GastoSalida) => (
    <>
      {g.es_fijo && (
        <span className={cn("rounded-full px-2 py-0.5 text-[11px] font-medium", CHIP_FIJO)}>
          Fijo
        </span>
      )}
      {g.estado === "ANULADO" && (
        <span
          title={g.motivo_anulacion ?? undefined}
          className={cn("rounded-full px-2 py-0.5 text-[11px] font-medium", CHIP_ANULADO)}
        >
          Anulado
        </span>
      )}
    </>
  );

  return (
    <div className="mt-4">
      <div className="flex flex-wrap gap-2">
        <label className="flex h-10 min-w-[220px] flex-1 items-center gap-2 rounded-full border bg-card px-3.5 text-[13px] focus-within:border-primary">
          <Search className="size-4 text-muted-foreground" aria-hidden="true" />
          <span className="sr-only">Buscar gastos</span>
          <input
            type="search"
            value={buscar}
            placeholder="Descripción, beneficiario o número…"
            onChange={(e) => {
              setBuscar(e.target.value);
              reiniciar();
            }}
            className="min-w-0 flex-1 bg-transparent outline-none placeholder:text-muted-foreground"
          />
        </label>
        <label className="contents">
          <span className="sr-only">Categoría</span>
          <select
            value={categoria}
            onChange={(e) => {
              setCategoria(e.target.value);
              reiniciar();
            }}
            className={FILTRO}
          >
            <option value="">Todas las categorías</option>
            {(categorias.data ?? []).map((c) => (
              <option key={c.id} value={c.id}>
                {c.nombre}
              </option>
            ))}
          </select>
        </label>
        <button
          type="button"
          aria-pressed={soloFijos}
          onClick={() => {
            setSoloFijos((s) => !s);
            reiniciar();
          }}
          className={cn(
            "h-10 rounded-full px-4 text-[13px]",
            soloFijos
              ? "bg-[#13254a] text-white dark:bg-white dark:text-[#13254a]"
              : "border bg-card hover:bg-muted",
          )}
        >
          Solo fijos
        </button>
      </div>

      {gastos.isPending ? (
        <Cargando />
      ) : gastos.error ? (
        <ErrorDeCarga error={gastos.error} />
      ) : elementos.length === 0 ? (
        <SinDatos>
          {termino || categoria || soloFijos
            ? "Ningún gasto coincide con los filtros."
            : "Sin gastos registrados en el mes."}
        </SinDatos>
      ) : (
        <>
          <div className="mt-4 hidden overflow-x-auto md:block">
            <table className="w-full border-separate border-spacing-0 text-[13px]">
              <thead>
                <tr className="text-left text-xs text-muted-foreground [&>th]:bg-muted [&>th]:px-3 [&>th]:py-2.5 [&>th]:font-medium [&>th]:whitespace-nowrap [&>th:first-child]:rounded-l-xl [&>th:last-child]:rounded-r-xl">
                  <th scope="col">Fecha</th>
                  <th scope="col">Gasto</th>
                  <th scope="col">Categoría</th>
                  <th scope="col">Medio</th>
                  <th scope="col" className="text-right">
                    Valor
                  </th>
                  <th scope="col">
                    <span className="sr-only">Acciones</span>
                  </th>
                </tr>
              </thead>
              <tbody className="[&_td]:border-b [&_td]:px-3 [&_td]:py-3 [&_td]:align-middle">
                {elementos.map((g) => {
                  const anulado = g.estado === "ANULADO";
                  return (
                    <tr key={g.id} className={cn(anulado && "text-muted-foreground")}>
                      <td className="whitespace-nowrap">
                        {fecha(g.fecha)}
                        <span className="block text-[11px] text-muted-foreground">{g.numero}</span>
                      </td>
                      <td>
                        <span className="flex flex-wrap items-center gap-2">
                          <span className={cn("text-sm", anulado && "line-through")}>
                            {g.descripcion}
                          </span>
                          {etiquetas(g)}
                        </span>
                        {(g.beneficiario ?? (anulado && g.motivo_anulacion)) && (
                          <span className="block text-xs text-muted-foreground">
                            {anulado ? `Motivo: ${g.motivo_anulacion ?? ""}` : g.beneficiario}
                          </span>
                        )}
                      </td>
                      <td>{g.categoria}</td>
                      <td className="whitespace-nowrap">{nombreDelMedio(g.medio_pago)}</td>
                      <td
                        className={cn(
                          "text-right text-sm whitespace-nowrap",
                          anulado && "line-through",
                        )}
                      >
                        {pesos(g.valor)}
                      </td>
                      <td className="w-10 text-right">{botonAnular(g)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <ul className="mt-3 md:hidden">
            {elementos.map((g) => {
              const anulado = g.estado === "ANULADO";
              return (
                <li key={g.id} className="flex items-start gap-3 border-t py-3.5">
                  <div className="min-w-0 flex-1">
                    <p className={cn("truncate text-sm font-medium", anulado && "line-through")}>
                      {g.descripcion}
                    </p>
                    <p className="mt-0.5 truncate text-xs text-muted-foreground">
                      {fecha(g.fecha)} · {g.categoria} · {nombreDelMedio(g.medio_pago)}
                    </p>
                    <p className="mt-1.5 flex gap-1.5">{etiquetas(g)}</p>
                  </div>
                  <span
                    className={cn(
                      "text-[15px] whitespace-nowrap",
                      anulado && "text-muted-foreground line-through",
                    )}
                  >
                    {pesos(g.valor)}
                  </span>
                  {botonAnular(g)}
                </li>
              );
            })}
          </ul>

          <nav
            aria-label="Páginas"
            className="mt-4 flex flex-wrap items-center justify-between gap-3 text-[13px] text-muted-foreground"
          >
            <span>
              {total} {total === 1 ? "gasto" : "gastos"} en el mes
            </span>
            <div className="flex gap-1.5">
              <button
                type="button"
                disabled={pagina === 0}
                onClick={() => {
                  setPagina((n) => n - 1);
                }}
                className="h-9 rounded-full border bg-card px-3.5 text-foreground disabled:opacity-40"
              >
                Anterior
              </button>
              <span className="flex h-9 items-center px-2">
                {pagina + 1} de {paginas}
              </span>
              <button
                type="button"
                disabled={pagina + 1 >= paginas}
                onClick={() => {
                  setPagina((n) => n + 1);
                }}
                className="h-9 rounded-full border bg-card px-3.5 text-foreground disabled:opacity-40"
              >
                Siguiente
              </button>
            </div>
          </nav>
        </>
      )}

      {anulando && (
        <Motivo
          titulo={`Anular ${anulando.numero}`}
          detalle={`${anulando.descripcion} por ${pesos(anulando.valor)}. Se excluye del mes y se conserva en el historial.`}
          accion="Anular gasto"
          peligro
          enviando={anular.isPending}
          alConfirmar={(motivo) => {
            anular.mutate({ id: anulando.id, motivo });
          }}
          alCerrar={() => {
            setAnulando(null);
          }}
        />
      )}
    </div>
  );
}
