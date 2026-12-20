import { Link } from "@tanstack/react-router";

import { LogoCuadro } from "@/componentes/marca/LogoEmpresa";
import { useMarca } from "@/componentes/marca/useMarca";
import type { GrupoMenu } from "@/navegacion/menu";
import { cn } from "@/lib/utils";

interface Props {
  grupos: GrupoMenu[];
  alNavegar?: () => void;
  className?: string;
}

export function BarraLateral({ grupos, alNavegar, className }: Props) {
  const { nombre } = useMarca();
  return (
    <aside className={cn("flex h-full w-60 flex-col bg-barra text-barra-texto", className)}>
      <div className="flex flex-col items-center gap-3 pt-8 pb-7">
        <LogoCuadro className="size-20 rounded-[20px] ring-1 ring-white/15" />
        <p className="max-w-full truncate px-4 font-titulo text-sm font-semibold tracking-[0.25em] text-white uppercase">
          {nombre}
        </p>
      </div>
      <nav aria-label="Menú principal" className="flex-1 overflow-y-auto px-3 pb-6">
        {grupos.map((grupo, i) => (
          <div key={grupo.titulo ?? i} className={cn(i > 0 && "mt-6")}>
            {grupo.titulo && (
              <p className="mb-2 px-3 text-[11px] font-semibold tracking-wider uppercase opacity-70">
                {grupo.titulo}
              </p>
            )}
            <ul className="space-y-1">
              {grupo.opciones.map(({ ruta, titulo, icono: Icono }) => (
                <li key={ruta}>
                  <Link
                    to={ruta}
                    onClick={alNavegar}
                    activeOptions={{ exact: ruta === "/" }}
                    className="flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm transition-colors hover:bg-barra-2 hover:text-white"
                    activeProps={{
                      className: "bg-white font-semibold text-foreground! hover:bg-white shadow-2",
                    }}
                  >
                    <Icono className="size-4" aria-hidden="true" />
                    {titulo}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
    </aside>
  );
}
