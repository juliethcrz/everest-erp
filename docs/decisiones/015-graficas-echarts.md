# ADR 015. Gráficas y mapas con Apache ECharts

**Estado:** aceptada · diciembre de 2026

## Contexto

El tablero y las estadísticas llevan gráficas de líneas, barras y donas, y un mapa de ventas por departamento y municipio de Colombia. Se usan sobre todo en celular, con conexión 3G.

## Decisión

Apache ECharts para todas las gráficas y para el mapa, alimentado con el GeoJSON del DANE. Se importa por partes y solo en las pantallas que lo usan.

## Consecuencias

Una sola librería que aprender, con mapas coropléticos nativos y buen rendimiento en celular (dibuja en canvas). Su peso no afecta el ingreso porque se descarga con la pantalla que lo necesita.

## Alternativas descartadas

Recharts con MapLibre: Recharts es la más usada con React, pero no hace mapas, y sumar MapLibre deja dos librerías que mantener.

## Nota de implementación (diciembre de 2026)

La geometría va como TopoJSON en `frontend/public/mapas` (los municipios comparten sus
bordes, así que pesa una fracción del GeoJSON) y se convierte en el navegador con
`topojson-client`. El mapa dibuja en canvas: con 1.121 municipios el SVG se vuelve lento al
arrastrar en el celular. El origen y cómo se preparó el archivo están en su `LEEME.md`.

