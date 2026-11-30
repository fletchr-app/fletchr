# The coach tools in the browser (specs/design/web-coach-tools.md), built from the repository root (build context "app").
# Only the built files go into the image below; Node stays in this stage. No .env is copied: the web build needs no server address.
FROM node:24-slim AS web
WORKDIR /src
COPY --from=app package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY --from=app vite.web.config.ts web.html tsconfig.json tsconfig.app.json tsconfig.node.json tsconfig.vitest.json env.d.ts ./
COPY --from=app public/favicon.svg ./public/favicon.svg
COPY --from=app shared ./shared
COPY --from=app src ./src
RUN npm run build-web

FROM python:3.14-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_DATA_DIR=/data \
    DJANGO_SHARED_DIR=/app/shared \
    DJANGO_WEB_ROOT=/app/webroot

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY . .
COPY --from=shared . /app/shared
COPY --from=web /src/dist-web /app/webroot
RUN DJANGO_SECRET_KEY=build uv run --no-dev python manage.py collectstatic --noinput

EXPOSE 8000
CMD ["sh", "-c", "uv run --no-dev python manage.py migrate --noinput && exec uv run --no-dev gunicorn config.wsgi --bind 0.0.0.0:8000"]
