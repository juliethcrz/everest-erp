# Everest ERP

Sistema de gestión para Everest, comercio de textiles para el hogar en Chiscas (Boyacá). Cubre inventario por sede, ventas de contado y a crédito con costo PEPS, cartera, compras y reportes.

## Stack

- **Backend:** Python 3.14, FastAPI, SQLAlchemy 2.1, Alembic
- **Frontend:** React, TypeScript, Vite, Tailwind CSS
- **Base de datos:** PostgreSQL en Neon
- **Despliegue:** Google Cloud Run con GitHub Actions

## Estado

Versión 0.5.0: backend completo. Siguiente fase: frontend. El detalle de cada versión está en [`CHANGELOG.md`](CHANGELOG.md).

## Desarrollo local

Backend, desde `backend` (terminal de VS Code):

```
uv sync
uv run alembic upgrade head
uv run uvicorn everest_api.main:app --reload
```

Frontend, desde `frontend`, en otra terminal:

```
npm install
npm run dev
```

La aplicación queda en http://localhost:5173 y Vite envía las peticiones `/api` al backend.
Si cambia la API, se regenera el cliente: desde `backend`,
`uv run python -m everest_api.exportar_openapi ../frontend/openapi.json`, y desde
`frontend`, `npm run api`.

Si nadie recuerda la contraseña de administración, desde `backend`:
`uv run python -m everest_api.restablecer_acceso` muestra los correos de los administradores
y permite poner una contraseña nueva.

Las decisiones de arquitectura están documentadas en [`docs/decisiones/`](docs/decisiones/README.md).
