import type { Ubicacion } from "@/api/generado/modelos";

/** «Tunja, Boyacá»; el departamento no se repite cuando se llama igual, como Bogotá. */
export function lugar(u: Ubicacion): string {
  return u.municipio === u.departamento ? u.municipio : `${u.municipio}, ${u.departamento}`;
}
