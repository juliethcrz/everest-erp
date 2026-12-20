# ADR 016. Rutas con TanStack Router y datos con TanStack Query

**Estado:** aceptada · diciembre de 2026

## Contexto

El frontend tiene pantallas públicas (ingreso, recuperación) y privadas que dependen de los permisos y de los módulos activos. Los datos se consultan periódicamente (ADR 006) y el cliente de la API se genera del contrato (ADR 011).

## Decisión

TanStack Router con rutas tipadas: un enlace a una ruta que no existe falla al compilar. La protección de las pantallas va en `beforeLoad` de cada ruta. TanStack Query maneja caché, reintentos y refresco; Orval genera sus hooks desde el OpenAPI. Cada pantalla se descarga al abrirla por primera vez.

## Consecuencias

Rutas, parámetros de búsqueda y datos quedan tipados de punta a punta. El token de acceso vive solo en memoria y una única renovación atiende a todas las peticiones que vencen a la vez.

## Alternativas descartadas

React Router: más conocido, pero sin tipos en rutas ni en parámetros de búsqueda sin trabajo adicional.
