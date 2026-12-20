# Etapa 1: compila el frontend. Node solo existe aquí; la imagen final no lo lleva
FROM node:22-slim AS pantallas

WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY frontend/ ./
RUN npm run build


# Etapa 2: instala las dependencias del backend con uv en un entorno aislado
FROM python:3.14-slim AS construccion

COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Primero solo las dependencias: Docker reutiliza esta capa mientras uv.lock no cambie
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY backend/src ./src
RUN uv sync --locked --no-dev


# Etapa 3: imagen final, sin uv, Node ni herramientas de desarrollo
FROM python:3.14-slim

RUN useradd --create-home --uid 1000 everest

WORKDIR /app
COPY --from=construccion --chown=everest:everest /app /app
COPY --from=pantallas --chown=everest:everest /frontend/dist /app/frontend

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    CARPETA_FRONTEND=/app/frontend

USER everest
EXPOSE 8080

# Cloud Run define el puerto en la variable PORT
CMD ["sh", "-c", "uvicorn everest_api.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
