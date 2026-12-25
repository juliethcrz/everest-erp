import { Box, Search, Trash2 } from "lucide-react";
import { type Dispatch, useState } from "react";

import type { Cotizacion, LineaCotizada, ProductoParaVender } from "@/api/generado/modelos";
import { useVentasProductosParaVender } from "@/api/generado/ventas/ventas";
import { aNumero, pesos, porcentaje } from "@/lib/formato";
import { useDemorado } from "@/lib/useDemorado";
import { cn } from "@/lib/utils";

import type { Accion, Linea } from "./estado";
import { Paso } from "./Paso";
import { useListaConTeclado } from "./useListaConTeclado";

interface Props {
  sedeId: string;
  sede: string;
  lineas: Linea[];
  cotizacion: Cotizacion | undefined;
  despachar: Dispatch<Accion>;
}

export function PasoProductos({ sedeId, sede, lineas, cotizacion, despachar }: Props) {
  const porId = new Map(cotizacion?.lineas.map((l) => [l.variante_id, l]));
  const unidades = lineas.reduce((s, l) => s + l.cantidad, 0);
  return (
    <Paso numero={2} titulo="Productos" subtitulo={`Precios y existencias de la sede ${sede}`}>
      <BuscarProducto
        sedeId={sedeId}
        alElegir={(p) => {
          despachar({ tipo: "agregar", producto: p });
        }}
      />
      {lineas.length === 0 ? (
        <p className="mt-4 rounded-2xl border border-dashed px-4 py-8 text-center text-sm text-muted-foreground">
          Buscar un producto por nombre o código y presionar Enter para agregarlo.
        </p>
      ) : (
        <>
          <div className="mt-4 hidden overflow-x-auto md:block">
            <table className="w-full border-separate border-spacing-0 text-[13px]">
              <thead>
                <tr className="text-left text-xs text-muted-foreground [&>th]:bg-muted [&>th]:px-3 [&>th]:py-2.5 [&>th]:font-medium [&>th:first-child]:rounded-l-xl [&>th:last-child]:rounded-r-xl">
                  <th scope="col">Producto</th>
                  <th scope="col" className="text-center">
                    Cant.
                  </th>
                  <th scope="col" className="text-right">
                    Descuento
                  </th>
                  <th scope="col" className="text-right">
                    Total
                  </th>
                  <th scope="col">
                    <span className="sr-only">Quitar</span>
                  </th>
                </tr>
              </thead>
              <tbody className="[&_td]:border-b [&_td]:px-3 [&_td]:py-3.5 [&_td]:align-middle">
                {lineas.map((l) => {
                  const c = porId.get(l.producto.variante_id);
                  return (
                    <tr key={l.producto.variante_id}>
                      <td>
                        <span className="block text-sm font-medium">{nombreDe(l)}</span>
                        <span className="block text-xs text-muted-foreground">
                          {l.producto.sku}
                          {` · ${pesos(l.producto.precio)} c/u`}
                        </span>
                        <Nota linea={l} cotizada={c} />
                      </td>
                      <td className="text-center">
                        <Cantidad linea={l} despachar={despachar} />
                      </td>
                      <td className="text-right">
                        <Descuento linea={l} cotizada={c} despachar={despachar} />
                      </td>
                      <td className="text-right text-sm whitespace-nowrap">
                        {c ? pesos(c.total) : "…"}
                      </td>
                      <td className="text-right">
                        <Quitar linea={l} despachar={despachar} />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <ul className="mt-3 md:hidden">
            {lineas.map((l) => {
              const c = porId.get(l.producto.variante_id);
              return (
                <li key={l.producto.variante_id} className="border-t py-3.5">
                  <div className="flex justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-sm font-medium">{nombreDe(l)}</p>
                      <p className="mt-0.5 text-xs text-muted-foreground">
                        {pesos(l.producto.precio)} c/u
                      </p>
                    </div>
                    <p className="text-[15px] whitespace-nowrap">{c ? pesos(c.total) : "…"}</p>
                  </div>
                  <div className="mt-2.5 flex items-center justify-between gap-2">
                    <Cantidad linea={l} despachar={despachar} grande />
                    <div className="flex items-center gap-2">
                      <Descuento linea={l} cotizada={c} despachar={despachar} />
                      <Quitar linea={l} despachar={despachar} />
                    </div>
                  </div>
                  <Nota linea={l} cotizada={c} />
                </li>
              );
            })}
          </ul>
          <div className="mt-3 flex flex-wrap justify-between gap-2 text-xs text-muted-foreground md:text-[13px]">
            <span>
              {lineas.length === 1 ? "1 producto" : `${String(lineas.length)} productos`} ·{" "}
              {unidades === 1 ? "1 unidad" : `${String(unidades)} unidades`}
            </span>
            {cotizacion && (
              <span>
                Descuento máximo permitido: {porcentaje(cotizacion.descuento_maximo_pct, 0)}
              </span>
            )}
          </div>
        </>
      )}
    </Paso>
  );
}

const nombreDe = (l: Linea) => [l.producto.nombre, l.producto.detalle].filter(Boolean).join(" · ");

function Nota({ linea, cotizada }: { linea: Linea; cotizada: LineaCotizada | undefined }) {
  if (cotizada?.problema) {
    return (
      <span role="alert" className="mt-1 block text-xs font-medium text-destructive">
        {cotizada.problema}
      </span>
    );
  }
  const quedan = (cotizada?.disponible ?? linea.producto.disponible) - linea.cantidad;
  if (quedan === 0)
    return (
      <span className="mt-1 block text-xs text-[#a25e0b] dark:text-alerta">
        Con esta venta se agota
      </span>
    );
  if (quedan > 0 && quedan <= linea.producto.stock_minimo) {
    return (
      <span className="mt-1 block text-xs text-[#a25e0b] dark:text-alerta">
        Existencias tras la venta: {quedan}
      </span>
    );
  }
  return null;
}

function Cantidad({
  linea,
  despachar,
  grande,
}: {
  linea: Linea;
  despachar: Dispatch<Accion>;
  grande?: boolean;
}) {
  const id = linea.producto.variante_id;
  const boton = cn(
    "flex items-center justify-center rounded-full text-base hover:bg-muted disabled:opacity-40",
    grande ? "size-9" : "size-8",
  );
  return (
    <span className="inline-flex items-center rounded-full border bg-card">
      <button
        type="button"
        aria-label={`Quitar una unidad de ${linea.producto.nombre}`}
        disabled={linea.cantidad <= 1}
        className={boton}
        onClick={() => {
          despachar({ tipo: "cantidad", varianteId: id, cantidad: linea.cantidad - 1 });
        }}
      >
        −
      </button>
      <input
        aria-label={`Cantidad de ${linea.producto.nombre}`}
        inputMode="numeric"
        value={linea.cantidad}
        onChange={(e) => {
          despachar({
            tipo: "cantidad",
            varianteId: id,
            cantidad: Number(e.target.value.replace(/\D/g, "")),
          });
        }}
        className="w-7 bg-transparent text-center text-sm outline-none"
      />
      <button
        type="button"
        aria-label={`Agregar una unidad de ${linea.producto.nombre}`}
        className={boton}
        onClick={() => {
          despachar({ tipo: "cantidad", varianteId: id, cantidad: linea.cantidad + 1 });
        }}
      >
        +
      </button>
    </span>
  );
}

function Descuento({
  linea,
  cotizada,
  despachar,
}: {
  linea: Linea;
  cotizada: LineaCotizada | undefined;
  despachar: Dispatch<Accion>;
}) {
  const [abierto, setAbierto] = useState(false);
  const { tipo, valor } = linea.descuento;
  const id = linea.producto.variante_id;
  if (!abierto && valor === 0) {
    return (
      <button
        type="button"
        onClick={() => {
          setAbierto(true);
        }}
        className="h-8 rounded-full border border-dashed px-3 text-xs text-muted-foreground hover:bg-muted"
      >
        Descuento
      </button>
    );
  }
  const cambiar = (t: typeof tipo, v: number) => {
    despachar({ tipo: "descuento", varianteId: id, descuento: { tipo: t, valor: v } });
  };
  const equivalente =
    cotizada && aNumero(cotizada.descuento) > 0
      ? tipo === "pct"
        ? `−${pesos(cotizada.descuento)}`
        : `${porcentaje(cotizada.descuento_pct)} del valor`
      : null;
  return (
    <span className="inline-flex flex-col items-end">
      <span className="inline-flex items-center gap-1.5 rounded-full border border-[#f2d6a6] bg-[#fffaf0] py-1 pr-1 pl-3 text-[13px] text-[#8a5a0b] dark:border-alerta/30 dark:bg-alerta/10 dark:text-alerta">
        <input
          aria-label={`Descuento de ${linea.producto.nombre} en ${tipo === "pct" ? "porcentaje" : "pesos"}`}
          inputMode="numeric"
          autoFocus={abierto && valor === 0}
          value={valor || ""}
          placeholder="0"
          onChange={(e) => {
            cambiar(tipo, Number(e.target.value.replace(/\D/g, "")));
          }}
          onBlur={() => {
            if (!valor) setAbierto(false);
          }}
          className={cn("bg-transparent text-right outline-none", tipo === "pct" ? "w-8" : "w-16")}
        />
        <span
          role="group"
          aria-label="Tipo de descuento"
          className="inline-flex rounded-full bg-card p-0.5"
        >
          {(["pct", "valor"] as const).map((t) => (
            <button
              key={t}
              type="button"
              aria-pressed={tipo === t}
              onMouseDown={(e) => {
                e.preventDefault();
              }}
              onClick={() => {
                cambiar(t, 0);
              }}
              className={cn(
                "rounded-full px-2 py-0.5 text-[11px]",
                tipo === t
                  ? "bg-[#13254a] text-white dark:bg-white dark:text-[#13254a]"
                  : "text-muted-foreground",
              )}
            >
              {t === "pct" ? "%" : "$"}
            </button>
          ))}
        </span>
      </span>
      {equivalente && (
        <span className="mt-1 text-[11px] text-[#a25e0b] dark:text-alerta">{equivalente}</span>
      )}
    </span>
  );
}

function Quitar({ linea, despachar }: { linea: Linea; despachar: Dispatch<Accion> }) {
  return (
    <button
      type="button"
      aria-label={`Quitar ${linea.producto.nombre}`}
      onClick={() => {
        despachar({ tipo: "quitar", varianteId: linea.producto.variante_id });
      }}
      className="inline-flex size-8 items-center justify-center rounded-full bg-muted text-muted-foreground hover:text-destructive"
    >
      <Trash2 className="size-[15px]" aria-hidden="true" />
    </button>
  );
}

function BuscarProducto({
  sedeId,
  alElegir,
}: {
  sedeId: string;
  alElegir: (p: ProductoParaVender) => void;
}) {
  const [texto, setTexto] = useState("");
  const buscar = useDemorado(texto.trim(), 200);
  const { data, isFetching } = useVentasProductosParaVender(
    { sede_id: sedeId, buscar, limite: 6 },
    { query: { enabled: buscar.length >= 2, placeholderData: (p) => p } },
  );
  const abierta = buscar.length >= 2 && texto.trim().length >= 2;
  const opciones = abierta ? (data ?? []) : [];
  const elegir = (i: number) => {
    const p = opciones[i];
    if (p && p.disponible > 0) {
      alElegir(p);
      setTexto("");
    }
  };
  const { activo, setActivo, alTeclear } = useListaConTeclado(opciones.length, elegir, () => {
    setTexto("");
  });

  return (
    <div className="relative">
      <label className="flex h-[46px] items-center gap-2.5 rounded-full border bg-card px-[18px] text-sm focus-within:border-primary focus-within:ring-4 focus-within:ring-primary/15">
        <Search className="size-[17px] text-muted-foreground" aria-hidden="true" />
        <span className="sr-only">Buscar producto</span>
        <input
          role="combobox"
          aria-expanded={abierta}
          aria-controls="productos-encontrados"
          aria-activedescendant={abierta && activo >= 0 ? `producto-${String(activo)}` : undefined}
          autoComplete="off"
          value={texto}
          onChange={(e) => {
            setTexto(e.target.value);
          }}
          onKeyDown={alTeclear}
          placeholder="Nombre o código del producto…"
          className="min-w-0 flex-1 bg-transparent outline-none placeholder:text-muted-foreground"
        />
      </label>
      {abierta && (
        <ul
          id="productos-encontrados"
          role="listbox"
          aria-label="Productos encontrados"
          aria-busy={isFetching}
          className="absolute inset-x-0 top-full z-20 mt-1.5 rounded-[18px] border bg-card p-1.5 shadow-[0_22px_44px_-24px_rgb(19_37_74/0.55)]"
        >
          {opciones.map((p, i) => {
            const agotado = p.disponible === 0;
            const bajo = !agotado && p.disponible <= p.stock_minimo;
            return (
              <li
                key={p.variante_id}
                id={`producto-${String(i)}`}
                role="option"
                aria-selected={i === activo}
                aria-disabled={agotado}
                onMouseEnter={() => {
                  setActivo(i);
                }}
                onMouseDown={(e) => {
                  e.preventDefault();
                  elegir(i);
                }}
                className={cn(
                  "flex items-center gap-3 rounded-xl px-3.5 py-2.5",
                  agotado ? "cursor-not-allowed opacity-55" : "cursor-pointer",
                  i === activo && !agotado && "bg-[#eef3fd] dark:bg-white/[0.06]",
                )}
              >
                <span
                  aria-hidden="true"
                  className="flex size-[38px] shrink-0 items-center justify-center rounded-[10px] bg-muted"
                >
                  <Box className="size-[17px] text-muted-foreground" />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-medium">
                    {[p.nombre, p.detalle].filter(Boolean).join(" · ")}
                  </span>
                  <span className="block text-xs text-muted-foreground">{p.sku}</span>
                </span>
                <span className="text-right">
                  <span className="block text-sm">{pesos(p.precio)}</span>
                  <span
                    className={cn(
                      "block text-xs",
                      agotado
                        ? "text-muted-foreground"
                        : bajo
                          ? "text-[#a25e0b] dark:text-alerta"
                          : "text-[#1f7a45] dark:text-exito",
                    )}
                  >
                    {agotado
                      ? "Agotado"
                      : bajo
                        ? `Quedan ${String(p.disponible)}`
                        : `${String(p.disponible)} en stock`}
                  </span>
                </span>
              </li>
            );
          })}
          {!isFetching && opciones.length === 0 && (
            <li className="px-3.5 py-2 text-xs text-muted-foreground">
              Ningún producto coincide con la búsqueda.
            </li>
          )}
          {opciones.length > 0 && (
            <li aria-hidden="true" className="px-3.5 pt-2 pb-1 text-xs text-muted-foreground">
              Enter agrega el resaltado · flechas para navegar
            </li>
          )}
        </ul>
      )}
    </div>
  );
}
