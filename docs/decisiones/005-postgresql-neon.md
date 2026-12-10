# ADR 005. PostgreSQL en Neon, con un proyecto aparte para desarrollo

**Estado:** aceptada · diciembre de 2026

## Contexto

Se necesita PostgreSQL administrado, gratuito y sin pausas largas. El desarrollo no debe gastar la cuota de producción.

## Decisión

Neon: proyecto `everest-dev` para desarrollo y `everest-prod` para producción. El CI levanta su propio PostgreSQL desechable. No se usa Docker Compose.

## Consecuencias

Desarrollar requiere internet. Las ramas de Neon permiten probar migraciones con una copia de los datos.

## Alternativas descartadas

Supabase: pausa los proyectos gratuitos tras una semana sin actividad. Render Postgres: la base gratuita vence a los 30 días. SQLite: no soporta bien varios usuarios a la vez.
