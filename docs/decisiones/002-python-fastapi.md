# ADR 002. Backend en Python con FastAPI

**Estado:** aceptada · diciembre de 2026

## Contexto

El primer andamiaje se hizo en NestJS. Se buscaba un lenguaje con alta demanda laboral, un ecosistema fuerte para datos y reportes, y un framework que no ocultara la arquitectura.

## Decisión

Python 3.14 con FastAPI. El andamiaje de NestJS quedó archivado fuera del repositorio.

## Consecuencias

Las capas (rutas, esquemas, servicios, datos) se construyen a mano y quedan visibles. FastAPI genera la documentación OpenAPI que alimenta los tipos del frontend.

## Alternativas descartadas

Django: resuelve mucho por su cuenta y esconde la arquitectura. Flask: obliga a armar validación y documentación a mano. Seguir con NestJS: válido, pero Python amplía el perfil técnico.
