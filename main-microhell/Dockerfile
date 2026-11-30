# stage 1: bake the React SPA so FastAPI can yeet static files
FROM node:22-slim AS webbuild
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY src ./src
COPY README.md ./
COPY --from=webbuild /web/dist ./web/dist

RUN uv sync --frozen --no-dev

EXPOSE 8080

CMD ["uv", "run", "fastapi", "run", "src/main_microhell/main.py", "--host", "0.0.0.0", "--port", "8080"]
