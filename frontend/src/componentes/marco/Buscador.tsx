import { useNavigate } from "@tanstack/react-router";
import { Search } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";

import type { OpcionMenu } from "@/navegacion/menu";
import { cn } from "@/lib/utils";

import { buscarPantallas } from "./buscar";

interface Props {
  opciones: OpcionMenu[];
  className?: string;
  /** Al elegir un resultado (en celular cierra el buscador). */
  alElegir?: () => void;
  autoFocus?: boolean;
}

/**
 * Buscador del sistema: lleva a cualquier pantalla escribiendo su nombre u otra palabra
 * («deudores» lleva a Cartera). Se abre con Ctrl + K. Es un combobox accesible.
 */
export function Buscador({ opciones, className, alElegir, autoFocus }: Props) {
  const navegar = useNavigate();
  const [consulta, setConsulta] = useState("");
  const [activo, setActivo] = useState(0);
  const [abierto, setAbierto] = useState(false);
  const entrada = useRef<HTMLInputElement>(null);
  const lista = useId();
  const resultados = buscarPantallas(opciones, consulta).slice(0, 6);
  const mostrar = abierto && consulta.trim() !== "";

  useEffect(() => {
    const atajo = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        entrada.current?.focus();
      }
    };
    window.addEventListener("keydown", atajo);
    return () => {
      window.removeEventListener("keydown", atajo);
    };
  }, []);

  const elegir = (opcion: OpcionMenu | undefined) => {
    if (!opcion) return;
    setConsulta("");
    setAbierto(false);
    entrada.current?.blur();
    alElegir?.();
    void navegar({ to: opcion.ruta });
  };

  return (
    <div className={cn("relative", className)}>
      <label className="flex h-12 items-center gap-3 rounded-full border border-[#c9d7f2] bg-white/90 px-5 text-sm shadow-[0_10px_26px_-16px_rgb(37_99_217/0.55)] backdrop-blur-md transition-colors focus-within:border-primary focus-within:bg-white md:h-14 md:px-6 md:text-base dark:border-white/15 dark:bg-white/10 dark:focus-within:bg-white/15">
        <Search className="size-[18px] shrink-0 text-primary md:size-5" aria-hidden="true" />
        <span className="sr-only">Buscar en el sistema</span>
        <input
          ref={entrada}
          type="search"
          role="combobox"
          aria-expanded={mostrar}
          aria-controls={lista}
          aria-autocomplete="list"
          aria-activedescendant={
            mostrar && resultados[activo] ? `${lista}-${String(activo)}` : undefined
          }
          autoFocus={autoFocus}
          value={consulta}
          placeholder="Buscar en el sistema…"
          className="min-w-0 flex-1 bg-transparent outline-none placeholder:text-muted-foreground"
          onChange={(e) => {
            setConsulta(e.target.value);
            setActivo(0);
            setAbierto(true);
          }}
          onFocus={() => {
            setAbierto(true);
          }}
          onBlur={() => {
            setAbierto(false);
          }}
          onKeyDown={(e) => {
            if (e.key === "ArrowDown") {
              e.preventDefault();
              setActivo((a) => Math.min(a + 1, resultados.length - 1));
            } else if (e.key === "ArrowUp") {
              e.preventDefault();
              setActivo((a) => Math.max(a - 1, 0));
            } else if (e.key === "Enter") {
              e.preventDefault();
              elegir(resultados[activo]);
            } else if (e.key === "Escape") {
              setConsulta("");
              entrada.current?.blur();
            }
          }}
        />
        <kbd className="hidden rounded-md border border-[#c9d7f2] bg-[#eef3fd] px-1.5 py-0.5 font-sans text-xs text-[#2563d9] lg:inline dark:border-white/15 dark:bg-white/10 dark:text-[#9bb8f0]">
          Ctrl K
        </kbd>
      </label>
      {mostrar && (
        <ul
          id={lista}
          role="listbox"
          aria-label="Pantallas"
          className="absolute inset-x-0 top-[calc(100%+6px)] z-40 overflow-hidden rounded-2xl border bg-popover p-1.5 shadow-3"
        >
          {resultados.length === 0 ? (
            <li className="px-3 py-2.5 text-[13px] text-muted-foreground">
              No hay pantallas con «{consulta.trim()}».
            </li>
          ) : (
            resultados.map((opcion, i) => {
              const Icono = opcion.icono;
              return (
                <li
                  key={opcion.ruta}
                  id={`${lista}-${String(i)}`}
                  role="option"
                  aria-selected={i === activo}
                  // mousedown para elegir antes de que el campo pierda el foco
                  onMouseDown={(e) => {
                    e.preventDefault();
                    elegir(opcion);
                  }}
                  onMouseEnter={() => {
                    setActivo(i);
                  }}
                  className={cn(
                    "flex cursor-pointer items-center gap-3 rounded-xl px-3 py-2.5 text-sm",
                    i === activo && "bg-muted",
                  )}
                >
                  <Icono className="size-4 text-muted-foreground" aria-hidden="true" />
                  {opcion.titulo}
                  <span className="ml-auto text-[11px] text-muted-foreground">
                    Ir a la pantalla
                  </span>
                </li>
              );
            })
          )}
        </ul>
      )}
    </div>
  );
}
