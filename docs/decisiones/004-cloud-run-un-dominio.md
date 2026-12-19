# ADR 004. Cloud Run sirve pantallas y API en un mismo dominio

**Estado:** aceptada · diciembre de 2026

## Contexto

La app debe estar en la nube, costar $0 y funcionar en cualquier navegador, incluido Safari en iPhone, que bloquea cookies entre sitios distintos.

## Decisión

Google Cloud Run sirve el frontend compilado y la API desde el mismo dominio. Configuración: `min-instances = 0`, `max-instances = 1`, alerta de presupuesto de 1 USD y secretos en Secret Manager.

## Consecuencias

No hay CORS y la cookie del refresh token es de primera parte. La cuenta de Google Cloud pide tarjeta; el tope de una instancia limita el gasto posible.

## Alternativas descartadas

Render: casi un minuto de arranque tras 15 minutos sin uso. Koyeb: eliminó el plan sin tarjeta. Frontend en Cloudflare Pages y API aparte: cookies entre sitios bloqueadas en algunos navegadores.
