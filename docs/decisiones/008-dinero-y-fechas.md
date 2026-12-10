# ADR 008. Dinero exacto y fechas en UTC

**Estado:** aceptada · diciembre de 2026

## Contexto

Los errores de redondeo descuadran la contabilidad, y una venta a las 11 p. m. no puede quedar con la fecha del día siguiente.

## Decisión

Dinero en `NUMERIC(14,2)` y `Decimal`. Fechas `timestamptz` en UTC, mostradas y agrupadas en hora de Bogotá.

## Consecuencias

Los reportes convierten la zona horaria al agrupar por día.

## Alternativas descartadas

`float`: 0.1 + 0.2 da 0.30000000000000004.
