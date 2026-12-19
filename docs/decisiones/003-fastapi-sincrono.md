# ADR 003. FastAPI síncrono

**Estado:** aceptada · diciembre de 2026

## Contexto

Las rutas pueden ser síncronas (`def` con `Session`) o asíncronas (`async def` con `AsyncSession`). Everest tendrá pocos usuarios simultáneos.

## Decisión

Rutas y acceso a datos síncronos. FastAPI ejecuta cada petición en un hilo aparte.

## Consecuencias

Menos fuentes de error: no hay riesgo de bloquear el event loop con una consulta síncrona. Si el sistema llega a una empresa con alta concurrencia, se migra por módulos, porque la lógica vive en los servicios.

## Alternativas descartadas

Asíncrono: más capacidad por instancia, pero más complejo de probar y depurar sin beneficio real para este volumen.
