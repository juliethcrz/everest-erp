# ADR 011. El contrato OpenAPI como fuente única de tipos

**Estado:** aceptada · diciembre de 2026

## Contexto

Frontend y backend escritos por separado tienden a desalinearse.

## Decisión

Los tipos de TypeScript y los esquemas Zod de los formularios se generan desde el OpenAPI de FastAPI.

## Consecuencias

Un cambio en la API que rompa una pantalla falla al compilar y en el CI, no en producción.

## Alternativas descartadas

Tipos escritos a mano: se desalinean con el tiempo.
