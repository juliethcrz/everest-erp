# Catálogo territorial

Departamentos y municipios con su código oficial DIVIPOLA, tomados del Marco
Geoestadístico Nacional del DANE (MGN 2018): 33 departamentos y 1.122 municipios y
áreas no municipalizadas.

Las coordenadas de cada municipio son un punto garantizado dentro de su límite oficial
(`representative_point` de Shapely). Excepción: Bogotá, cuyo límite incluye la zona rural
de Sumapaz; para ella se usa el centro de la ciudad (4.60971, -74.08175).

La migración que crea las tablas carga estos archivos; no se editan a mano en la base.
