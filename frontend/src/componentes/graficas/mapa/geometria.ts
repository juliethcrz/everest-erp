import type { Feature, FeatureCollection, Position } from "geojson";
import { feature, mesh } from "topojson-client";
import type { GeometryCollection, Topology } from "topojson-specification";

/** El TopoJSON del DANE que sirve Vite desde `public/mapas` (ver su LEEME). */
export const URL_MAPA = "/mapas/colombia-municipios-mgn2022.json";

export interface Propiedades {
  codigo: string;
  nombre: string | null;
  dpto: string;
}

export interface Geometria {
  municipios: FeatureCollection<Feature["geometry"], Propiedades>;
  /** Límites entre departamentos, para dibujarlos más marcados que los de municipio. */
  departamentos: Position[][];
  nombres: Map<string, string>;
}

type Topologia = Topology<{ municipios: GeometryCollection<Propiedades> }>;

// mesh() no conserva el tipo de las propiedades: se leen con cuidado
const departamento = (g: { properties?: object }) =>
  g.properties && "dpto" in g.properties ? String(g.properties.dpto) : "";

export function decodificar(topologia: Topologia): Geometria {
  const objeto = topologia.objects.municipios;
  const municipios: Geometria["municipios"] = feature(topologia, objeto);
  const limites = mesh(topologia, objeto, (a, b) => departamento(a) !== departamento(b));
  const nombres = new Map<string, string>();
  for (const f of municipios.features) nombres.set(f.properties.codigo, f.properties.nombre ?? "");
  return { municipios, departamentos: limites.coordinates, nombres };
}

export async function cargarGeometria(): Promise<Geometria> {
  const respuesta = await fetch(URL_MAPA);
  if (!respuesta.ok) throw new Error("No fue posible cargar el mapa de Colombia");
  return decodificar((await respuesta.json()) as Topologia);
}

function recorrer(coordenadas: unknown, punto: (x: number, y: number) => void): void {
  if (!Array.isArray(coordenadas)) return;
  if (typeof coordenadas[0] === "number") {
    punto(coordenadas[0], coordenadas[1] as number);
    return;
  }
  for (const c of coordenadas) recorrer(c, punto);
}

/**
 * El recuadro que encierra los municipios con ventas, con un margen alrededor y un tamaño
 * mínimo para que un solo municipio no quede ampliado hasta perder el contexto.
 * Devuelve las esquinas como las pide ECharts: [[oeste, norte], [este, sur]].
 */
export function encuadre(
  geometria: Geometria,
  codigos: Set<string>,
  minimo = 0.9,
): [[number, number], [number, number]] | null {
  let oeste = Infinity;
  let este = -Infinity;
  let sur = Infinity;
  let norte = -Infinity;
  for (const f of geometria.municipios.features) {
    if (!codigos.has(f.properties.codigo)) continue;
    recorrer((f.geometry as { coordinates?: unknown }).coordinates, (x, y) => {
      oeste = Math.min(oeste, x);
      este = Math.max(este, x);
      sur = Math.min(sur, y);
      norte = Math.max(norte, y);
    });
  }
  if (!Number.isFinite(oeste)) return null;
  const ancho = Math.max(minimo, (este - oeste) * 1.2);
  const alto = Math.max(minimo, (norte - sur) * 1.2);
  const x = (oeste + este) / 2;
  const y = (sur + norte) / 2;
  return [
    [x - ancho / 2, y + alto / 2],
    [x + ancho / 2, y - alto / 2],
  ];
}
