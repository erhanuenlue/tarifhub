# syntax=docker/dockerfile:1
# TarifHub Change Analyst API (ADR-030 and ADR-035, proposed): tools/commentary_rag/analyst_api.py
# with the ingestion package (frozen records, edition comparison, manifest import) and the e5 extra.
# It serves the briefs, runs the edition import the console starts (the manifest import of the
# records in a child process without an API key) and the agent; generated text comes from the
# ollama service. The build context is the repository root, narrowed by Dockerfile.dockerignore beside this
# file to the build inputs and the pilot's tracked modules (never its local/ folder).
# Data is not baked in: deploy/docker-compose.analyst.yml provisions the public BAG originals,
# the SQLite database and the e5 model into a volume (analyst_provision.py).

# Image pinned by digest 2026-10-29 (ghcr.io/astral-sh/uv 0.13.6 index digest).
FROM ghcr.io/astral-sh/uv:0.13.6@sha256:af22a52f5eafef3d78e551599d405c02df61919d18028f0cea8eda93bc9986d0 AS uv

# Base image pinned by digest 2026-06-11 (python:3.12-slim manifest-list digest).
FROM python:3.12-slim@sha256:a39549e211a16149edf74e5fdc9ef03a6767e46cd987c5048b6659b6c9904c94 AS runtime

# poppler-utils: pdftotext and pdfinfo read the originals, pdftoppm renders a page for the viewer.
RUN apt-get update \
    && apt-get install -y --no-install-recommends poppler-utils \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/venv/bin:$PATH" \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=0 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

# The ingestion package with its ai extra (sentence-transformers for e5, the locked anthropic
# client) and its trace extra (OpenTelemetry), exactly as uv.lock pins them; --locked fails
# instead of re-resolving.
COPY services/ingestion/pyproject.toml services/ingestion/uv.lock services/ingestion/README.md /app/services/ingestion/
COPY services/ingestion/src /app/services/ingestion/src
RUN --mount=from=uv,source=/uv,target=/usr/local/bin/uv \
    --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-editable --extra ai --extra trace --project /app/services/ingestion

# The pilot's modules and public records (results/, split/split.json and split/freeze.json, whose
# pin holdout.py checks before it reads the split), the manifest the installation serves and its
# start manifest (the first edition only: the later one is imported from the browser), and the
# three manifests holdout.py pins for the lock (it fails closed without them): the two whose
# document hashes and effective dates it locks by, and the verified intake records of the two 2026
# commentaries, without which it withholds both and provisions nothing.
COPY tools/commentary_rag /app/tools/commentary_rag
COPY data/manifests/bag-al.json data/manifests/bag-al-start.json \
    data/manifests/bag-al-commentaries-2021-2023.json data/manifests/bag-al-2024-2025.json \
    data/manifests/bag-al-commentaries-2026.json \
    /app/data/manifests/

# The lock reads the split, its freeze record and every manifest holdout.py pins, and fails closed
# without one. The build stops here when one of them is missing from the image or is not the bytes
# pinned (the check prints nothing of them); tools/commentary_rag/test_analyst_image.py checks the
# COPY above and the build context against the pins without building.
RUN python -c "import sys; sys.path.insert(0, '/app/tools/commentary_rag'); import holdout; holdout.lock()"

RUN useradd --create-home --uid 1001 appuser \
    && mkdir -p /data /app/data/raw /run/analyst \
    && chown -R 1001 /data /app/data/raw /run/analyst
USER 1001

# Everything mutable lives in the volumes: /data (tariff database, e5 cache, page cache, run
# records), /app/data/raw (the originals, at the paths the manifest names) and /run/analyst (the
# generated password of the installation's PostgreSQL, which holds the store and the index).
ENV TARIFHUB_DB_URL=sqlite:////data/al.db \
    TARIFHUB_ANALYST_MANIFEST=/app/data/manifests/bag-al.json \
    TARIFHUB_ANALYST_START_MANIFEST=/app/data/manifests/bag-al-start.json \
    TARIFHUB_ANALYST_CACHE=/data/cache \
    TARIFHUB_ANALYST_RUNS=/data/runs \
    TARIFHUB_ANALYST_PROVISION_RECORD=/data/provision.json \
    HF_HOME=/data/hf

EXPOSE 8090
HEALTHCHECK --interval=10s --timeout=5s --retries=12 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8090/api/v1/health', timeout=4)"
CMD ["uvicorn", "analyst_api:app", "--app-dir", "/app/tools/commentary_rag", "--host", "0.0.0.0", "--port", "8090"]
