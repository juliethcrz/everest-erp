import { useConfiguracionMarca } from "@/api/generado/configuracion/configuracion";

export type Fondo = "claro" | "oscuro";

function direccion(fondo: Fondo, version: string | null | undefined): string | null {
  if (!version) return null;
  return `/api/configuracion/marca/logo?fondo=${fondo}&v=${encodeURIComponent(version)}`;
}

/** Nombre, logos y contacto de la empresa: públicos, se ven antes de iniciar sesión. */
export function useMarca() {
  const { data } = useConfiguracionMarca({ query: { staleTime: 10 * 60_000 } });
  const claro = direccion("claro", data?.logo_version);
  const oscuro = direccion("oscuro", data?.logo_oscuro_version);
  return {
    nombre: data?.nombre ?? "Everest",
    correo: data?.correo ?? null,
    telefono: data?.telefono ?? null,
    claro,
    oscuro,
    /** La versión que se lee mejor sobre ese fondo; si solo hay una, esa. */
    logoPara: (fondo: Fondo) => (fondo === "oscuro" ? (oscuro ?? claro) : (claro ?? oscuro)),
  };
}
