# ADR 001. Alcance: un ERP para Everest, instalable por cliente

**Estado:** aceptada · diciembre de 2026

## Contexto

Everest necesita un sistema propio y la idea es ofrecerlo luego a otros comercios. Aislar datos de varias empresas en una misma base (multi-tenant) agrega complejidad que hoy no se justifica.

## Decisión

Cada cliente tiene su propia instalación y su propia base de datos. Una tabla `empresa` guarda los datos del negocio para que nada quede escrito a mano en el código.

## Consecuencias

Un cliente nuevo implica una instalación nueva. A cambio, los datos de un cliente nunca pueden mezclarse con los de otro.

## Alternativas descartadas

Multi-tenant con una columna `empresa_id` en cada tabla: descartado por el riesgo de fugas entre empresas y el costo de probarlo.
