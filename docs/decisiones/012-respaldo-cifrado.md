# ADR 012. Respaldo diario cifrado fuera de Neon

**Estado:** aceptada · diciembre de 2026

## Contexto

El plan gratuito de Neon solo restaura hasta 6 horas atrás y depende de un único proveedor.

## Decisión

GitHub Actions ejecuta cada noche un `pg_dump`, lo cifra y lo guarda en otro proveedor. Cada mes se prueba una restauración.

## Consecuencias

Pérdida máxima ante desastre (RPO) de 24 horas y recuperación (RTO) en menos de una hora.

## Alternativas descartadas

Confiar solo en el proveedor: sin plan B si la cuenta o el servicio fallan.
