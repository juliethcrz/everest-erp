import { useConfiguracionMarca } from "@/api/generado/configuracion/configuracion";

/** Nombre, logo y contacto de la empresa: públicos, se ven antes de iniciar sesión. */
export function useMarca() {
  const { data } = useConfiguracionMarca({ query: { staleTime: 10 * 60_000 } });
  return {
    nombre: data?.nombre ?? "Everest",
    correo: data?.correo ?? null,
    telefono: data?.telefono ?? null,
    logo: data?.logo_version
      ? `/api/configuracion/marca/logo?v=${encodeURIComponent(data.logo_version)}`
      : null,
  };
}
