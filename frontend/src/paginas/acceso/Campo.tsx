import { Eye, EyeOff, type LucideIcon } from "lucide-react";
import { useId, useState } from "react";
import type * as React from "react";

import { cn } from "@/lib/utils";

interface Props extends React.ComponentProps<"input"> {
  etiqueta: string;
  icono: LucideIcon;
  error?: string | undefined;
}

/**
 * Campo en forma de píldora, como en el diseño aprobado. La etiqueta se lee en voz alta
 * aunque no se vea, y el error queda enlazado al campo.
 */
export function Campo({ etiqueta, icono: Icono, error, type, className, ...props }: Props) {
  const id = useId();
  const [visible, setVisible] = useState(false);
  const esClave = type === "password";

  return (
    <div className={cn("grid min-w-0 grid-cols-1 gap-1.5", className)}>
      <label
        htmlFor={id}
        className={cn(
          "flex h-[57px] items-center gap-4 rounded-full bg-white/72 pr-2.5 pl-[22px] shadow-[inset_0_0_0_1px_rgb(255_255_255/0.9)] transition-shadow focus-within:shadow-[inset_0_0_0_2px_var(--enlace)] dark:bg-white/6 dark:shadow-[inset_0_0_0_1px_rgb(255_255_255/0.16)]",
          error && "shadow-[inset_0_0_0_2px_var(--destructive)]!",
        )}
      >
        <Icono className="size-[22px] shrink-0 stroke-[1.7]" aria-hidden="true" />
        <span className="sr-only">{etiqueta}</span>
        <input
          id={id}
          type={esClave && visible ? "text" : type}
          placeholder={etiqueta}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? `${id}-error` : undefined}
          className="min-w-0 flex-1 bg-transparent text-base text-marca outline-none placeholder:text-[#6b7489] dark:placeholder:text-[#93a3bd]"
          {...props}
        />
        {esClave && (
          <button
            type="button"
            onClick={() => {
              setVisible((v) => !v);
            }}
            className="flex size-11 items-center justify-center rounded-full outline-none hover:bg-black/5 focus-visible:ring-2 focus-visible:ring-ring/50 dark:hover:bg-white/10"
            aria-label={visible ? "Ocultar la contraseña" : "Mostrar la contraseña"}
          >
            {visible ? (
              <Eye className="size-[22px] stroke-[1.7]" />
            ) : (
              <EyeOff className="size-[22px] stroke-[1.7]" />
            )}
          </button>
        )}
      </label>
      {error && (
        <p id={`${id}-error`} className="pl-[22px] text-sm text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}

/** El botón principal de las pantallas de acceso. */
export function BotonAcceso({ className, ...props }: React.ComponentProps<"button">) {
  return (
    <button
      className={cn(
        "flex h-14 w-full items-center justify-center gap-3 rounded-full bg-marca-boton text-[19px] font-semibold text-white shadow-[0_16px_30px_-16px_rgb(16_38_79/0.85)] transition-colors outline-none hover:brightness-110 focus-visible:ring-[3px] focus-visible:ring-enlace/40 disabled:opacity-60",
        className,
      )}
      {...props}
    />
  );
}
