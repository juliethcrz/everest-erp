import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { ErrorApi } from "@/api/errores";
import type { ClaveImpulsor } from "@/api/generado/modelos";
import { proyeccionesRestablecerImpulsor } from "@/api/generado/proyecciones/proyecciones";

import { IMPULSOR } from "./textos";

/** Vuelve un impulsor al valor calculado; el ajuste queda en el historial. */
export function useRestablecer(clave: ClaveImpulsor) {
  const consultas = useQueryClient();
  return useMutation({
    mutationFn: () => proyeccionesRestablecerImpulsor(clave),
    onSuccess: () => {
      toast.success(`${IMPULSOR[clave].nombre}: se restableció el valor calculado`);
      void consultas.invalidateQueries();
    },
    onError: (e) => {
      toast.error(e instanceof ErrorApi ? e.message : "No fue posible restablecer el impulsor");
    },
  });
}
