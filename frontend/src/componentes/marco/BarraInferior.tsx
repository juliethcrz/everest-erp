import { Link } from "@tanstack/react-router";
import { Ellipsis } from "lucide-react";

import type { GrupoMenu } from "@/navegacion/menu";
import { cn } from "@/lib/utils";

interface Props {
  grupos: GrupoMenu[];
  alAbrirMenu: () => void;
  className?: string;
}

/** Menú del celular: las cuatro primeras pantallas y «Más» para el resto. */
export function BarraInferior({ grupos, alAbrirMenu, className }: Props) {
  const principales = grupos.flatMap((g) => g.opciones).slice(0, 4);
  const item =
    "flex flex-1 flex-col items-center gap-0.5 rounded-full py-1.5 text-[10px] text-muted-foreground";
  return (
    <nav
      aria-label="Menú principal"
      className={cn(
        "fixed inset-x-0 bottom-0 z-30 flex gap-1 rounded-none border-x-0 border-b-0 vidrio px-2.5 pt-2 pb-[max(0.75rem,env(safe-area-inset-bottom))] print:hidden",
        className,
      )}
    >
      {principales.map(({ ruta, titulo, icono: Icono }) => (
        <Link
          key={ruta}
          to={ruta}
          activeOptions={{ exact: ruta === "/" }}
          className={item}
          activeProps={{ className: "bg-card font-medium text-foreground! shadow-1" }}
        >
          <Icono className="size-[19px]" aria-hidden="true" />
          <span className="max-w-full truncate">{titulo}</span>
        </Link>
      ))}
      <button type="button" onClick={alAbrirMenu} className={item}>
        <Ellipsis className="size-[19px]" aria-hidden="true" />
        Más
      </button>
    </nav>
  );
}
