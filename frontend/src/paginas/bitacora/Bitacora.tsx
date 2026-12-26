import { ChevronLeft, ChevronRight, RotateCcw, X } from "lucide-react";
import { useState } from "react";

import { useBitacoraFiltros, useBitacoraListar } from "@/api/generado/bitacora/bitacora";
import type { RegistroBitacora } from "@/api/generado/modelos";
import { Cargando, ErrorDeCarga, SinDatos, Tarjeta } from "@/componentes/tarjetas/Tarjeta";
import { cn } from "@/lib/utils";

import { DetalleRegistro } from "./DetalleRegistro";
import { TONO, accion, nombreEntidad } from "./textos";

const POR_PAGINA = 25;
const CAMPO =
  "h-9 min-w-0 rounded-lg border bg-background px-2.5 text-[13px] outline-none focus:border-primary";

interface Filtros {
  usuario: string;
  entidad: string;
  accion: string;
  desde: string;
  hasta: string;
}
const VACIOS: Filtros = { usuario: "", entidad: "", accion: "", desde: "", hasta: "" };

const fechaHora = (f: string) =>
  new Date(f).toLocaleString("es-CO", { dateStyle: "medium", timeStyle: "short" });

/** Bitácora inalterable: quién hizo qué y cuándo, con la opción de revertir. */
export function Bitacora() {
  const [filtros, setFiltros] = useState<Filtros>(VACIOS);
  const [pagina, setPagina] = useState(0);
  const [abierto, setAbierto] = useState<RegistroBitacora | null>(null);
  const opciones = useBitacoraFiltros();
  const lista = useBitacoraListar(
    {
      ...Object.fromEntries(Object.entries(filtros).filter(([, v]) => v !== "")),
      limite: POR_PAGINA,
      desplazamiento: pagina * POR_PAGINA,
    },
    { query: { placeholderData: (p) => p } },
  );
  const total = lista.data?.total ?? 0;
  const paginas = Math.max(1, Math.ceil(total / POR_PAGINA));
  const filtrando = Object.values(filtros).some((v) => v !== "");
  const cambiar = (c: Partial<Filtros>) => {
    setFiltros((f) => ({ ...f, ...c }));
    setPagina(0);
  };

  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-4">
      <div>
        <h1 className="text-[28px] leading-tight font-normal tracking-tight md:text-[34px] xl:text-[40px]">
          Bitácora
        </h1>
        <p className="mt-2 text-sm text-muted-foreground md:text-[15px]">
          Registro inalterable de las acciones de los usuarios. La base de datos rechaza cualquier
          modificación o borrado.
        </p>
      </div>

      <Tarjeta
        titulo="Movimientos registrados"
        subtitulo={
          lista.data
            ? `${new Intl.NumberFormat("es-CO").format(total)} registros${filtrando ? " con los filtros aplicados" : ""}`
            : undefined
        }
      >
        <div className="mt-4 grid grid-cols-2 gap-2 md:grid-cols-[repeat(5,minmax(0,1fr))_auto]">
          <select
            aria-label="Usuario"
            value={filtros.usuario}
            onChange={(e) => {
              cambiar({ usuario: e.target.value });
            }}
            className={CAMPO}
          >
            <option value="">Todos los usuarios</option>
            {opciones.data?.usuarios.map((u) => (
              <option key={u} value={u}>
                {u}
              </option>
            ))}
          </select>
          <select
            aria-label="Módulo"
            value={filtros.entidad}
            onChange={(e) => {
              cambiar({ entidad: e.target.value });
            }}
            className={CAMPO}
          >
            <option value="">Todos los módulos</option>
            {opciones.data?.entidades.map((e) => (
              <option key={e} value={e}>
                {nombreEntidad(e)}
              </option>
            ))}
          </select>
          <select
            aria-label="Acción"
            value={filtros.accion}
            onChange={(e) => {
              cambiar({ accion: e.target.value });
            }}
            className={CAMPO}
          >
            <option value="">Todas las acciones</option>
            {opciones.data?.acciones.map((a) => (
              <option key={a} value={a}>
                {accion(a).nombre}
              </option>
            ))}
          </select>
          <input
            type="date"
            aria-label="Desde"
            value={filtros.desde}
            max={filtros.hasta || undefined}
            onChange={(e) => {
              cambiar({ desde: e.target.value });
            }}
            className={CAMPO}
          />
          <input
            type="date"
            aria-label="Hasta"
            value={filtros.hasta}
            min={filtros.desde || undefined}
            onChange={(e) => {
              cambiar({ hasta: e.target.value });
            }}
            className={CAMPO}
          />
          <button
            type="button"
            disabled={!filtrando}
            onClick={() => {
              cambiar(VACIOS);
            }}
            className="inline-flex h-9 items-center justify-center gap-1.5 rounded-full border px-3 text-xs hover:bg-muted disabled:opacity-40"
          >
            <X className="size-3.5" aria-hidden="true" />
            Limpiar
          </button>
        </div>

        {lista.isPending ? (
          <Cargando />
        ) : !lista.data ? (
          <ErrorDeCarga error={lista.error} />
        ) : lista.data.elementos.length === 0 ? (
          <SinDatos>No hay registros con esos filtros.</SinDatos>
        ) : (
          <>
            <ul className="mt-3">
              {lista.data.elementos.map((r) => {
                const a = accion(r.accion);
                return (
                  <li key={r.id} className="border-t">
                    <button
                      type="button"
                      onClick={() => {
                        setAbierto(r);
                      }}
                      className="grid w-full grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-1 py-3 text-left text-[13px] hover:bg-muted/50 md:grid-cols-[150px_minmax(0,1.2fr)_minmax(0,1fr)_minmax(0,3fr)_200px]"
                    >
                      <span className="text-xs text-muted-foreground md:order-none">
                        {fechaHora(r.fecha)}
                      </span>
                      <span
                        className={cn(
                          "justify-self-end rounded-full px-2 py-0.5 text-[11px] font-medium md:hidden",
                          TONO[a.tono],
                        )}
                      >
                        {a.nombre}
                      </span>
                      <span className="hidden truncate md:block">{r.usuario}</span>
                      <span className="hidden truncate text-muted-foreground md:block">
                        {nombreEntidad(r.entidad)}
                      </span>
                      <span className="col-span-2 min-w-0 md:col-span-1">
                        <span className="line-clamp-2">{r.descripcion}</span>
                        <span className="text-[11px] text-muted-foreground md:hidden">
                          {r.usuario} · {nombreEntidad(r.entidad)}
                        </span>
                      </span>
                      <span className="hidden items-center gap-2 justify-self-end md:flex">
                        {r.reversion?.disponible && (
                          <RotateCcw
                            className="size-3.5 text-muted-foreground"
                            aria-label="Se puede revertir"
                          />
                        )}
                        <span
                          className={cn(
                            "rounded-full px-2 py-0.5 text-[11px] font-medium whitespace-nowrap",
                            TONO[a.tono],
                          )}
                        >
                          {a.nombre}
                        </span>
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
            <div className="mt-3 flex items-center justify-between text-xs text-muted-foreground">
              <span>
                Página {pagina + 1} de {paginas}
              </span>
              <div className="flex gap-1">
                <button
                  type="button"
                  aria-label="Página anterior"
                  disabled={pagina === 0}
                  onClick={() => {
                    setPagina((p) => p - 1);
                  }}
                  className="inline-flex size-8 items-center justify-center rounded-full border hover:bg-muted disabled:opacity-30"
                >
                  <ChevronLeft className="size-4" aria-hidden="true" />
                </button>
                <button
                  type="button"
                  aria-label="Página siguiente"
                  disabled={pagina + 1 >= paginas}
                  onClick={() => {
                    setPagina((p) => p + 1);
                  }}
                  className="inline-flex size-8 items-center justify-center rounded-full border hover:bg-muted disabled:opacity-30"
                >
                  <ChevronRight className="size-4" aria-hidden="true" />
                </button>
              </div>
            </div>
          </>
        )}
      </Tarjeta>

      {abierto && (
        <DetalleRegistro
          registro={abierto}
          alCerrar={() => {
            setAbierto(null);
          }}
        />
      )}
    </div>
  );
}
