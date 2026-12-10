# ADR 010. Facturación electrónica prevista, construida en la versión 2

**Estado:** aceptada · diciembre de 2026

## Contexto

Everest estará obligado a facturar electrónicamente, pero integrar un proveedor autorizado no cabe en la v1.

## Decisión

La venta guarda desde ya tipo y número de documento del cliente, IVA por línea y numeración. La facturación será un módulo aparte con una interfaz definida.

## Consecuencias

En la versión 2 se conecta un proveedor sin tocar el módulo de ventas ni migrar ventas antiguas.

## Alternativas descartadas

Ignorarla hasta la v2: obligaría a migrar todas las ventas históricas.
