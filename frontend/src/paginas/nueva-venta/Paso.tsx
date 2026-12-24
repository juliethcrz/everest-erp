import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

interface Props {
  numero: number;
  titulo: string;
  subtitulo: string;
  accion?: ReactNode;
  className?: string;
  children: ReactNode;
}

/** Cada uno de los tres pasos de la venta: cliente, productos y pago. */
export function Paso({ numero, titulo, subtitulo, accion, className, children }: Props) {
  const id = `paso-${String(numero)}`;
  return (
    <section
      aria-labelledby={id}
      className={cn(
        "min-w-0 rounded-[20px] tarjeta bg-card p-[18px] md:px-6 md:py-[22px]",
        className,
      )}
    >
      <header className="flex items-start gap-3">
        <span
          aria-hidden="true"
          className="flex size-7 shrink-0 items-center justify-center rounded-full bg-[#13254a] text-[13px] font-medium text-white dark:bg-white dark:text-[#13254a]"
        >
          {numero}
        </span>
        <div className="min-w-0 flex-1 pt-0.5">
          <h2 id={id} className="text-base font-medium">
            {titulo}
          </h2>
          <p className="mt-0.5 text-xs text-muted-foreground">{subtitulo}</p>
        </div>
        {accion}
      </header>
      <div className="mt-4">{children}</div>
    </section>
  );
}

/** Aviso en una franja de color, para lo que la vendedora debe saber antes de confirmar. */
export function Aviso({
  tono = "ambar",
  icono,
  children,
}: {
  tono?: "ambar" | "rojo" | "azul";
  icono: ReactNode;
  children: ReactNode;
}) {
  const colores = {
    ambar: "bg-[#fdf3e1] text-[#8a5a0b] dark:bg-alerta/15 dark:text-alerta",
    rojo: "bg-[#fdecec] text-[#a12828] dark:bg-destructive/15 dark:text-destructive",
    azul: "bg-[#eef3fd] text-[#1f4fb0] dark:bg-primary/15 dark:text-[#8db6fa]",
  }[tono];
  return (
    <div
      role="note"
      className={cn(
        "flex items-start gap-2.5 rounded-[14px] px-3.5 py-2.5 text-[13px] leading-snug",
        colores,
      )}
    >
      <span className="mt-px shrink-0 [&_svg]:size-4">{icono}</span>
      <div>{children}</div>
    </div>
  );
}
