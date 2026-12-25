# Mapa de Colombia por municipios

`colombia-municipios-mgn2022.json` es un TopoJSON con los 1.121 municipios y áreas no
municipalizadas del Marco Geoestadístico Nacional del DANE (versión 2022), con su código
DIVIPOLA. Lo usa el mapa de ventas del tablero y de Estadísticas.

## Origen

- Límites: DANE, Marco Geoestadístico Nacional 2022 (datos abiertos).
- Conversión a TopoJSON: proyecto `jacasta2/colombian_map` (licencia MIT), archivo
  `from_shapefiles/municipios/mapa_municipios.json`. Ese proyecto agranda San Andrés y
  Providencia y las acerca al continente para que se vean: el mapa las muestra fuera de
  escala, como un recuadro.
- Falta Mapiripana (94663), que el MGN 2022 ya no trae como área aparte. Sus ventas siguen
  contando en las cifras; solo no se pinta.

## Cómo se preparó

Con [mapshaper](https://github.com/mbloch/mapshaper) 0.8, tomando los nombres del mismo
catálogo DIVIPOLA del backend (`backend/src/everest_api/modulos/territorio/datos`):

```
mapshaper -i mapa_municipios.json -rename-layers municipios \
  -each 'codigo=codigo_municipio_s; delete codigo_municipio_s; delete codigo_municipio_n' \
  -join municipios.csv keys=codigo,codigo fields=nombre string-fields=codigo \
  -each 'dpto=codigo.slice(0,2)' \
  -simplify 20% keep-shapes \
  -o format=topojson quantization=10000 colombia-municipios-mgn2022.json
```

Pesa 1,2 MB (unos 270 KB comprimido). Se descarga solo al abrir un mapa y el navegador lo
guarda. Si el DANE publica un MGN nuevo, se repite el proceso con otro nombre de archivo
para que ningún navegador se quede con el anterior.
