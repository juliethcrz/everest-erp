import { trazo } from "@/componentes/graficas/trazo";
import { cn } from "@/lib/utils";

interface Props {
  valores: number[];
  color: string;
  className?: string;
}

/** Mini gráfica de área de las tarjetas de indicadores. Decorativa: la cifra va al lado. */
export function Sparkline({ valores, color, className }: Props) {
  const d = trazo(valores);
  if (!d) return null;
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 200 48"
      preserveAspectRatio="none"
      className={cn("block h-10 w-full", className)}
    >
      {/* Relleno con transparencia del mismo color: sirve igual en modo claro y oscuro */}
      <path d={`${d} L200 48 L0 48 Z`} fill={color} fillOpacity={0.14} />
      <path d={d} fill="none" stroke={color} strokeWidth="2" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}
