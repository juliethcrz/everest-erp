import { Moon, Sun } from "lucide-react";

import { cambiarTema, useTema } from "@/lib/tema";
import { cn } from "@/lib/utils";

const OPCIONES = [
  { tema: "claro", etiqueta: "Modo claro", Icono: Sun },
  { tema: "oscuro", etiqueta: "Modo oscuro", Icono: Moon },
] as const;

export function SelectorTema({ className }: { className?: string }) {
  const tema = useTema();
  return (
    <div
      role="group"
      aria-label="Tema de la pantalla"
      className={cn(
        "flex gap-0.5 rounded-full bg-[#1e3359] p-1 shadow-[0_6px_18px_-8px_rgb(19_37_74/0.6)]",
        className,
      )}
    >
      {OPCIONES.map(({ tema: opcion, etiqueta, Icono }) => (
        <button
          key={opcion}
          type="button"
          aria-label={etiqueta}
          aria-pressed={tema === opcion}
          onClick={() => {
            cambiarTema(opcion);
          }}
          className={cn(
            "flex h-9 w-10 items-center justify-center rounded-full text-white transition-colors outline-none focus-visible:ring-2 focus-visible:ring-white/70",
            tema === opcion ? "bg-[#3a5079]" : "hover:bg-white/10",
          )}
        >
          <Icono className="size-[18px]" fill="currentColor" aria-hidden="true" />
        </button>
      ))}
    </div>
  );
}
