# syntax=docker/dockerfile:1
# One image for the API, the ingestion worker and the migration step; docker-compose.prod.yml
# gives each its own command. docs/deploy.md explains every choice below.
# Build: docker build -t jobmatch-api:<tag> .

ARG PYTHON_IMAGE=python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14

FROM ghcr.io/astral-sh/uv:0.13.13@sha256:b22461f453ec935bce4a4c3f81f6a0b108868936a28d19ba268187a561bb27af AS uv

# --- Build: the virtual environment, exactly as uv.lock says -------------------------------
FROM ${PYTHON_IMAGE} AS build
COPY --from=uv /uv /bin/uv
# Compile .pyc now (faster start), copy instead of hard-link (the cache is another file
# system), no dev tools, and the image's own Python (never a downloaded one).
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_DEV=1 UV_PYTHON_DOWNLOADS=0
WORKDIR /app
# Dependencies first, in their own layer: changing the code doesn't reinstall them.
# --locked fails the build if uv.lock doesn't match pyproject.toml.
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project --no-editable
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
# --no-editable: the project is installed into .venv, so the runtime needs no source tree.
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-editable

# --- Models: downloaded once at build time, so no container fetches them at run time ------
FROM build AS models
ENV FASTEMBED_CACHE_PATH=/opt/models
RUN /app/.venv/bin/python -c "\
from fastembed import TextEmbedding; \
from fastembed.rerank.cross_encoder import TextCrossEncoder; \
TextEmbedding('BAAI/bge-small-en-v1.5'); \
TextCrossEncoder('Xenova/ms-marco-MiniLM-L-6-v2')" \
 && chmod -R a+rX /opt/models

# --- Runtime: Python, the environment and the models; no uv, no compiler, no source -------
FROM ${PYTHON_IMAGE} AS runtime
RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --no-create-home --home-dir /nonexistent \
    --shell /usr/sbin/nologin app
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
COPY --from=models /opt/models /opt/models
COPY alembic.ini ./
# Files belong to root and are read-only for the app user: a compromised process can't
# change the code it runs. HF_HUB_OFFLINE: use the models in the image, never download.
ENV PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    FASTEMBED_CACHE_PATH=/opt/models \
    HF_HUB_OFFLINE=1 \
    JOBMATCH_ENVIRONMENT=production
USER app
EXPOSE 8000
# Liveness only (the process answers). docker-compose.prod.yml checks /ready instead.
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"]
# Two worker processes; on SIGTERM uvicorn stops accepting, lets requests in flight finish for
# up to 20 s, then exits. --no-proxy-headers: client addresses come from app config
# (JOBMATCH_TRUSTED_PROXIES), never from uvicorn's own trust of 127.0.0.1 (docs/security.md).
CMD ["uvicorn", "jobmatch_ai.api.app:app", "--host", "0.0.0.0", "--port", "8000", \
     "--workers", "2", "--no-proxy-headers", "--timeout-graceful-shutdown", "20"]
