import { AlertCircle, CheckCircle2 } from "lucide-react";
import type * as React from "react";

import { cn } from "@/lib/utils";

/** Avisos dentro de la tarjeta de acceso: un error o una confirmación. */
export function Mensaje({
  tipo,
  children,
}: {
  tipo: "error" | "exito";
  children: React.ReactNode;
}) {
  const Icono = tipo === "error" ? AlertCircle : CheckCircle2;
  return (
    <div
      role={tipo === "error" ? "alert" : "status"}
      className={cn(
        "flex items-start gap-3 rounded-2xl px-4 py-3 text-sm",
        tipo === "error"
          ? "bg-destructive-suave text-[#b3261e] dark:bg-[#e2504f]/15 dark:text-[#ffb4ab]"
          : "bg-exito-suave text-[#1f7a55] dark:bg-[#3dbe8b]/15 dark:text-[#8fe0bd]",
      )}
    >
      <Icono className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
      <div>{children}</div>
    </div>
  );
}
