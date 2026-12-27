FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS build
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

FROM python:3.12-slim-bookworm
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
COPY --from=build /app/.venv .venv
COPY alembic.ini ./
COPY migrations migrations
COPY src src
USER 10001
CMD alembic upgrade head && exec uvicorn main:app --app-dir src --host 0.0.0.0
