FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY src ./src
COPY README.md ./

RUN uv sync --frozen --no-dev

EXPOSE 8000

# thin data plane — if mongo aint ready yet, compose healthchecks got u
CMD ["uv", "run", "fastapi", "run", "src/db_micopain/main.py", "--host", "0.0.0.0", "--port", "8000"]
