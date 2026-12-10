# ADR 009. Sede en el modelo desde el primer día

**Estado:** aceptada · diciembre de 2026

## Contexto

Everest planea abrir en Tunja. Agregar sedes después obligaría a reestructurar inventario y ventas.

## Decisión

Stock, compras y ventas llevan `sede_id` aunque al inicio exista solo Chiscas.

## Consecuencias

Cada consulta de inventario filtra por sede.

## Alternativas descartadas

Agregar la sede cuando se abra Tunja: migración costosa con datos reales.
