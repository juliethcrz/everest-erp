import { Dialog } from "radix-ui";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/** Ventana modal con el estilo de la aplicación: título, descripción, cuerpo y pie. */
export function Ventana({
  titulo,
  descripcion,
  alCerrar,
  pie,
  ancho = "md",
  children,
}: {
  titulo: ReactNode;
  descripcion?: ReactNode;
  alCerrar: () => void;
  pie?: ReactNode;
  ancho?: "sm" | "md" | "lg";
  children: ReactNode;
}) {
  return (
    <Dialog.Root
      open
      onOpenChange={(abierta) => {
        if (!abierta) alCerrar();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-foreground/40" />
        <Dialog.Content
          className={cn(
            "fixed top-1/2 left-1/2 z-50 flex max-h-[90vh] -translate-x-1/2 -translate-y-1/2 flex-col rounded-[20px] bg-card shadow-3",
            ancho === "sm" && "w-[min(94vw,420px)]",
            ancho === "md" && "w-[min(94vw,540px)]",
            ancho === "lg" && "w-[min(96vw,760px)]",
          )}
        >
          <div className="px-6 pt-6">
            <Dialog.Title className="text-lg font-medium">{titulo}</Dialog.Title>
            {descripcion ? (
              <Dialog.Description className="mt-1 text-sm text-muted-foreground">
                {descripcion}
              </Dialog.Description>
            ) : (
              <Dialog.Description className="sr-only">{titulo}</Dialog.Description>
            )}
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto px-6 py-4">{children}</div>
          {pie && <div className="flex justify-end gap-2 border-t px-6 py-4">{pie}</div>}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

export const BOTON_PRIMARIO =
  "inline-flex h-10 items-center justify-center gap-2 rounded-full bg-[#0e0f11] px-5 text-sm font-medium text-white hover:opacity-90 disabled:opacity-40 dark:bg-white dark:text-[#0e0f11]";
export const BOTON_SECUNDARIO =
  "inline-flex h-10 items-center justify-center gap-2 rounded-full border bg-card px-4 text-sm hover:bg-muted disabled:opacity-40";
export const CAMPO =
  "h-10 w-full min-w-0 rounded-lg border bg-background px-3 text-sm outline-none focus:border-primary disabled:opacity-60";
