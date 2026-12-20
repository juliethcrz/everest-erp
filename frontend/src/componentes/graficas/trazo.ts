/** Convierte una serie en el trazo de una línea dentro de una caja de 200×48. */
export function trazo(valores: number[]): string {
  if (valores.length === 0) return "";
  const min = Math.min(...valores);
  const max = Math.max(...valores);
  const rango = max - min || 1;
  const paso = valores.length > 1 ? 200 / (valores.length - 1) : 0;
  return valores
    .map((v, i) => {
      const x = valores.length > 1 ? i * paso : 100;
      const y = 44 - ((v - min) / rango) * 38;
      return `${i === 0 ? "M" : "L"}${x.toFixed(1)} ${y.toFixed(1)}`;
    })
    .join(" ");
}
