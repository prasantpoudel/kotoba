FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS build
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --no-cache --frozen --no-dev --no-install-project

FROM python:3.12-slim-bookworm
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
COPY --from=build /app/.venv .venv
COPY alembic.ini ./
COPY migrations migrations
COPY src src
COPY setup setup
# A private host umask must not block the unprivileged runtime.
RUN chmod -R a+rX alembic.ini migrations src setup
USER 10001
CMD exec uvicorn main:app --app-dir src --host 0.0.0.0
