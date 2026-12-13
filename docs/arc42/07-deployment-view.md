# Deployment View

> **Update 2026-12-13:** the Docker, Compose and Helm parts of this chapter describe the base as submitted on 3 July
> 2026 (`530f850`). They were removed on 13 Dec 2026 ([ADR-009 addendum](../adr/009-docker-kubernetes-helm.md)).
> Current deployment: native processes, see the section below.

As submitted on 3 July 2026, tarifhub shipped as a set of independently containerised sub-systems. This chapter shows the
deployment topology, the chosen architecture style and why, and the evidence that the
solution is actually runnable, both under Docker Compose and on Kubernetes. The runtime
proof is captured here as quoted output plus illustrative screenshots, so it can be followed
from the document alone. Full verbatim capture is in
[`docs/evidence/2026-06-13-distribution.md`](../evidence/2026-06-13-distribution.md).

## Current deployment: native processes (since 13 Dec 2026)

Every part runs as a native process from a clone of the repository. Each Python service installs from its own lockfile
(`uv sync --frozen`), and CI fails when a lockfile no longer matches its `pyproject.toml` (`uv lock --check` in job
`python`); the console installs with `npm ci`.

| Process | Started with | Port |
|---|---|---|
| ingestion batch | `python -m tarifhub_ingest.cli`, runs to completion | none |
| ingestion review API | `uvicorn tarifhub_ingest.main:app` | 8000 by default |
| serving (L1) | `scripts/run_serving.sh` or `uvicorn tarifhub_serving.main:app` | 8000 |
| Change Analyst API | `uvicorn analyst_api:app` ([start](../agents/change-analyst.md#start)) | 8090 |
| console (TarifGuard) | `npm run dev` | 3000 |

The review API and serving both default to port 8000: when both run, start one of them on another port (`--port`).
The stores are SQLite files by default; a PostgreSQL with pgvector is optional and one you run yourself (no local start
is documented; CI's job `python-parity` supplies one as a service container). The Change Analyst asks a local model
through Ollama, which runs natively on the Mac's GPU through Metal, or Claude through the Anthropic API with the
reader's own key and a dollar limit ([ADR-033](../adr/033-local-models.md)). The figure and the sections below show
the base as submitted on 3 July 2026.

## Sub-systems and their containers

Each container in the [building-block view](05-building-block-view.md) maps to exactly one image.
The boundary that matters is the **freeze line**: everything left of it runs pre-freeze and
may use AI. Everything right of it is the deterministic value path and ships no LLM client.

![Deployment topology: k3d Kubernetes (Helm) and CI/CD](../img/diagrams/deployment-view.png)

> **Figure: The deployment topology of the base as submitted on 3 July 2026 (`530f850`; Docker, Compose and Helm removed on 13 Dec 2026).** The Helm chart for the k3d Kubernetes proof: an nginx ingress in front of the read/serve workloads (serving, MCP, console, TarifIQ) and the ingestion review API, over a Postgres-plus-pgvector store, with two optional L3 stubs off by default. Ingestion runs as two distinct workloads: the long-running review API (a Deployment plus Service the console reaches via INGEST_BASE_URL) and the run-to-completion batch pipeline (a Kubernetes Job, or a CronJob on a schedule). CI builds every image and a gated workflow deploys the docs to Pages. Local development uses docker-compose with profiles.

| Sub-system | Layer | Image | Port | Side of freeze line |
|---|---|---|---|---|
| `ingestion` | L0 harmonisation | `tarifhub-ingestion` | 8000 (review API) · batch (Job) | write, pre-freeze (AI seam lives here) |
| `serving` | L1 TarifCore | `tarifhub-serving` | 8000 | read, post-freeze (deterministic) |
| `mcp` | L1 TarifMCP | `tarifhub-mcp` | 8090 | read, post-freeze (proxy) |
| `intelligence` | L2 TarifIQ | `tarifhub-intelligence` | 8070 | read, post-freeze (deterministic rules) |
| `tarifguard` | L3 console | `tarifhub-tarifguard` | 3000 | read (UI over serving) |
| `kassenflow`, `meldepilot` | L3 apps (stubs) | `tarifhub-{kassenflow,meldepilot}` | 3001/3002 | read (UI), `enabled: false` by default |
| `db` | data | `pgvector/pgvector:pg16` | 5432 | system of record |
| `minio` | object store | `minio/minio` | 9000/9001 | raw source artifacts (ADR-007) |

The **graded MVP value path is L0 ingestion → L1 serving/MCP → L3 console**, over the
database. The L2 `intelligence` service and the L3 `kassenflow`/`meldepilot` apps are
post-CAS-scope scaffolds ([§5](05-building-block-view.md)). They are packaged like every
other sub-system so the chart and Compose can bring up the full topology, but they sit
outside the MVP value path (`kassenflow`/`meldepilot` ship `enabled: false` in the chart).
All read-side sub-systems, in or out of the MVP path, stay post-freeze and ship no LLM client.

### Not deployed: the commentary RAG pilot (except the Change Analyst API)

The commentary pilot (`tools/commentary_rag/`, [ADR-025](../adr/025-commentary-retrieval.md)) has no port, with one exception since 2026-12-02: its Change Analyst API, started natively on port 8090 (above; its Compose installation of 2 to 13 Dec 2026 is in the history below). It runs on a developer machine from the repository root through `uv` in the ingestion project's environment with the `ai` extra (the locked `anthropic` client and the e5 stack), with poppler's `pdftotext` installed and, for `prepare`, the e5 model already in the local Hugging Face cache. `plan` and `run` read `ANTHROPIC_API_KEY` from the root `.env` through `uv run --env-file` and reach the Anthropic API directly; the other steps and the tests need no network (pytest-socket blocks Python sockets in each test). Its outputs are files, not tables: JSON records and an append-only JSONL ledger in `tools/commentary_rag/results/` (committed), and passage text, raw requests and responses and the human-review files in the git-ignored `tools/commentary_rag/local/`. There is no passage table in PostgreSQL and no monitoring, and its runs send no telemetry; an offline tracing demonstration can send synthetic spans to a local Phoenix ([§8](08-crosscutting-concepts.md#observability)). In CI only its offline tests run, in their own `commentary-rag` job ([§13](13-test-strategy.md#what-ci-runs-per-pr)).

### History, dated 2 to 13 Dec 2026

The standalone Change Analyst (ADR-030) as it ran from 2 to 13 December 2026, kept as the record of what the addenda of ADR-030, ADR-033 and ADR-035 cite; the installation was removed on 13 Dec 2026. `deploy/docker-compose.analyst.yml` (Compose project `tarifhub-change-analyst`) runs the Change Analyst journey on its own ([ADR-030](../adr/030-change-analyst-api.md), [ADR-035](../adr/035-edition-import-section-reading.md)), without the rest of the platform, without supplied credentials and without any file from a developer's home directory. `analyst-provision` (image `tarifhub-analyst:local` from `deploy/analyst/Dockerfile`, the ingestion package with its `ai` extra and poppler) downloads exactly the originals the manifest pins for every edition, by URL and SHA-256 on bag.admin.ch, imports only the first edition (the start manifest `data/manifests/bag-al-start.json`, January 2026) into SQLite with the deterministic manifest import, fetches the pinned e5 revision and writes a random password for the installation's PostgreSQL into its own volume; on a provisioned volume it downloads nothing, and `ANALYST_OFFLINE=1` makes it refuse any download. `analyst-db` (pgvector image pinned by digest) holds the store and the passage index, on the internal network only, its password read from that file. `analyst-api` serves from the volumes on an internal network with no route out and runs the edition import the page starts; its manifest import runs in a child process without an API key. The console (`apps/tarifguard`'s image) publishes `/change-analyst` on 127.0.0.1:3300 (`ANALYST_CONSOLE_PORT`). For the bounded agent and the section reading, `ollama-provision` pulls Qwen3-4B once into a volume and checks its blob against the pinned SHA-256, and `ollama` serves it on the internal network (CPU only: Docker on macOS has no Metal). A local Phoenix receives one trace per brief, answer and import job, named by its run or job ID; its UI is published on 127.0.0.1:6006 only (`ANALYST_PHOENIX_PORT`). Measured on 2026-12-02 for ADR-030 (Linux ARM64, Docker on the M1 Pro): fresh volumes provisioned in 25 s and the stack healthy in 38 s (72 s with the model pull), a later start without network in 15 s, a local answer in about 4 minutes on the container's CPU ([evidence](../evidence/2026-12-02-change-analyst.md)); the import of July 2026 is measured in the [evidence of ADR-035](../evidence/2026-12-03-change-analyst-import.md). Since Round 6 of PR #87 (2026-12-05) the frozen holdout admits a commentary only on a verified intake record (`tools/commentary_rag/split/README.md`). Since 2026-12-06 the two 2026 commentaries of the committed manifests each have one (`data/manifests/bag-al-commentaries-2026.json`, pinned in `holdout.py`, approved by Erhan as curator), so `analyst-provision` imports the first edition and `analyst-api` and the console start; between the two dates provisioning stopped before it fetched or read anything ("the frozen holdout locks every edition it lists"). The image holds every manifest the lock pins: its build runs the lock once and stops when one is missing or is not the bytes pinned (`deploy/analyst/Dockerfile`), and `tools/commentary_rag/test_analyst_image.py` checks the Dockerfile and its build context against the pins without building. The figures above were measured before the rule of Round 6; a second installation provisioned from fresh volumes after the admission (Compose project `tarifhub-4700` on 127.0.0.1:3301, up in 112 s) and the journey of 4700.00 on it are recorded in the [evidence of 2026-12-06](../evidence/2026-12-06-change-analyst-4700-real.md).

## Style choice: distributed services along the freeze line

The CAS rubric treats a **modular monolith** as equally valid as
**distributed services**. The choice must simply be justified. tarifhub chooses distributed
services, decomposed along the freeze line ([ADR-002](../adr/002-freeze-line-decomposition.md)):
the value-path invariant ("no AI computes or mutates a billing value at serve time") becomes a
*process boundary* rather than a convention inside one process. The serving package's runtime
dependencies name no LLM client, and the frozen AST test `services/serving/tests/test_serving_boundary.py`
enforces it. The read side runs, scales and fails independently of the AI-rich write
side, whose quality profile is opposite. The cost is a shared schema as the integration
contract ([ADR-003](../adr/003-canonical-record-model.md)). A modular monolith would have
been a legitimate alternative but would reduce the freeze line to an in-process convention.
Packaging is one lockfile per service, each service started natively; as submitted on 3 July 2026 it was one image
per sub-system, one Helm chart and Compose ([ADR-009](../adr/009-docker-kubernetes-helm.md)), removed on 13 Dec 2026.
PostgreSQL 16 + pgvector is the single store ([ADR-006](../adr/006-postgres-pgvector.md)).

## Local development (as submitted 3 July 2026): Docker Compose with profiles

Two compose files cover two deliberately different jobs, and both are kept because the
documentation and scripts reference both. The root `docker-compose.yml` is the **full
local-development profile**: it layers every read/serve sub-system, including the two
out-of-scope L3 demo stubs, on top of the database via profiles, so the offline test suite
needs nothing running and a developer brings up as much or as little of the stack as a task
needs:

- default: `db` + `minio` only.
- `--profile services`: adds `serving` (FastAPI) and `intelligence` (TarifIQ).
- `--profile apps`: adds `tarifguard`, `mcp`, `kassenflow`, `meldepilot`. They reach serving and
  TarifIQ inside the project, so combine it with `--profile services`; on its own, against a
  serving run on the host, it needs `TARIFHUB_COMPOSE_SERVING_URL` (below).

`deploy/docker-compose.yml` is the **canonical app-plus-batch deployment**: the wired
write-side review loop and the run-to-completion ingestion batch, mirroring the Helm
Deployment-vs-Job split. It is intentionally a smaller, production-shaped service set (no
MCP, no `intelligence`, no demo stubs), not a second copy of the local-development file:

- `--profile app`: `db` + the ingestion **review API** (`GET /review/queue`, `POST /review`)
  + `serving` + the `tarifguard` console. The console reaches the review API through
  `INGEST_BASE_URL` (`http://ingestion:8000`), so the human-in-the-loop write-back
  (console to `POST /review` to validate to freeze to audit) runs end to end. The review API
  carries a `/health` healthcheck and reports healthy: it is a long-running service.
- `--profile batch`: the run-to-completion **batch pipeline** (`ingestion-batch`), the same
  image with its CMD overridden to the ingestion CLI. It loads, harmonises and freezes a
  bundled source, then exits (`restart: "no"`, no healthcheck): a one-shot, not a service. Run
  it with `docker compose -f deploy/docker-compose.yml --profile batch run --rm ingestion-batch`.
  In this file it writes its own offline SQLite mirror (a fixed, credential-free URL) with the
  stub embedder; only under the e5 overlay (`deploy/docker-compose.e5.yml`) does it write to the
  Compose Postgres, with a URL built from the same credential parts as the other containers,
  because only the 1024-dim e5 vectors fit the `vector(1024)` column.
- `--profile objects`: `minio` for raw source artifacts.

The two files therefore differ on purpose in both service set and host ports. In the root
local-development file the app and intelligence sub-systems reach serving and TarifIQ inside the
project by default (`http://serving:8000`, `http://intelligence:8070`, both from the `services`
profile); only to run the `apps` profile alone against a serving started on the host by
`scripts/run_serving.sh` does a developer set `TARIFHUB_COMPOSE_SERVING_URL=http://host.docker.internal:8000`
(`TARIFHUB_COMPOSE_TARIFIQ_URL` likewise). These Compose-only names keep a host
`SERVING_BASE_URL`, which local tools set to `localhost`, out of the containers.
`deploy/docker-compose.yml` likewise keeps everything on the Compose network, where the ingestion **review API** takes host 8000 and
`serving` is therefore published on host 8001 (both still listen on container port 8000) while
the console reaches its backends container-to-container (`http://serving:8000`,
`http://ingestion:8000`). There the host-port choice is only a developer-convenience detail.

### Loopback binding and local credentials

Both Compose files publish every port on `127.0.0.1` only, in every profile, both MinIO ports
and the demo stubs included (the verification overlay already did). The console and the
services answer without a login by design ([ADR-013](../adr/013-demo-scope.md)), so the local
stacks are reachable from the developer's machine but not from its network. Inside the
containers the servers still listen on all interfaces, as the container network needs; the
host-side publish decides the exposure. `http://127.0.0.1:<port>` and `localhost` both work
(clients fall back from `::1` to `127.0.0.1`). This isolation needs Docker Engine 28.0.0 or
later: on older engines, hosts on the same network segment can reach ports published to
localhost ([Docker: publishing ports](https://docs.docker.com/engine/network/port-publishing/#publishing-ports)).
Check with `docker version --format '{{.Server.Version}}'`; the 2026-11-29 smoke ran on Engine
29.9.3 (Docker Desktop for Mac).

!!! warning "Every Compose command needs both passwords"
    Every `docker compose` command on either file, overlays included and even `up -d db`, `ps`
    or `logs`, needs `TARIFHUB_PG_PASSWORD` and `TARIFHUB_MINIO_ROOT_PASSWORD` set: Compose
    interpolates every service, inactive profiles included, and stops with a message while one
    is unset. `docker-compose.yml` reads the repository-root `.env`, but
    `deploy/docker-compose.yml` reads `deploy/.env`, not the root one: from the repository
    root pass `--env-file .env`, or export both passwords in the shell.

The local credentials are configured once, as five variables with the same names in both files
and the overlays. The Compose files hold no credential:

| Variable | Used by | Required | Allowed values |
|---|---|---|---|
| `TARIFHUB_PG_USER`, `TARIFHUB_PG_DB` | `db`, its healthcheck, every Postgres `TARIFHUB_DB_URL` of a container | no, default `tarifhub` | `A-Z`, `a-z`, `0-9`, `_` |
| `TARIFHUB_PG_PASSWORD` | `db`, every Postgres `TARIFHUB_DB_URL` of a container | yes | `A-Z`, `a-z`, `0-9`, `_` |
| `TARIFHUB_MINIO_ROOT_USER` | `minio` | no, default `tarifhub` | at least 3 characters |
| `TARIFHUB_MINIO_ROOT_PASSWORD` | `minio` | yes | at least 8 characters |

An unset password stops `docker compose config` and `up` with a message instead of falling back.
Each Postgres URL of a container, the e5 batch's included, is built from the parts
(`postgresql://<user>:<password>@db:5432/<db>`) without escaping, and no container URL is taken
whole from the host: the host's own `TARIFHUB_DB_URL` (the `localhost` form for host-run tools)
never reaches a container. Because Compose cannot validate a character set, the `db` container
checks the three Postgres values before Postgres starts and stops with exit 64 and a message if
one is empty or holds anything outside `A-Z`, `a-z`, `0-9` and `_`; dependent containers then
never start. `openssl rand -hex 16` gives a valid password. Its healthcheck probes
`127.0.0.1` over TCP with the quoted names, so dependents (the e5 batch included) start only once
the final server accepts TCP connections.
The serving image bakes no database URL: Compose and the Helm chart (which composes the URL from
its `db` Secret) always set it. The values live in the developer's shell or `.env`; Compose reads
the `.env` next to the first `-f` file (so `deploy/` for `deploy/docker-compose.yml`) or an
explicit `--env-file`, and the verification overlay takes fresh throwaway values from the shell.
Compose never exports what it reads to the developer's shell, so host-side recipes that build a
Postgres URL (`scripts/run_serving.sh`, `scripts/init_db.sh`, a `TARIFHUB_PG_TEST_URL`) need the
variables exported in that shell. Loading the root `.env` with `set -a; . ./.env; set +a` works
only for a trusted file in shell syntax (`NAME=value`, no spaces around `=`), because Compose's
env-file syntax also accepts forms a shell reads differently, such as `NAME = value`; otherwise
export the values explicitly.
Postgres applies the password only when it initialises an empty data volume.

Same-project clients reach serving over the Compose network (above), on every platform.
`host.docker.internal` is needed only for the host-run serving case; on Docker Desktop for Mac,
where it was measured, it reaches ports published on `127.0.0.1` and a host-run serving started
by `scripts/run_serving.sh`. On Linux Docker Engine (not measured here), `host-gateway` resolves
to the bridge address, on which a port published on `127.0.0.1` does not listen, so a host-run
serving must listen there too (`scripts/run_serving.sh` listens on all interfaces). The captures
quoted below (Evidence 2 and the 2026-06-19 run) predate this change and still show `0.0.0.0`; the
[compose loopback smoke (2026-11-29)](../evidence/2026-11-29-compose-loopback-smoke.md) records
the new binding per port, the credential wiring and a review round trip through the console.

## Evidence 1: every sub-system image builds in CI

Removed 2026-12-13.

The `images` job (`.github/workflows/ci.yml`, on pull requests and on `main`, after `python` +
`security`) builds every `services/*/Dockerfile` and `apps/*/Dockerfile`. The BuildKit
"naming to" lines from the CI log, one per image, show all seven building:

```text
naming to docker.io/library/tarifhub-ingestion:ci     done
naming to docker.io/library/tarifhub-intelligence:ci  done
naming to docker.io/library/tarifhub-mcp:ci           done
naming to docker.io/library/tarifhub-serving:ci       done
naming to docker.io/library/tarifhub-kassenflow:ci    done
naming to docker.io/library/tarifhub-meldepilot:ci    done
naming to docker.io/library/tarifhub-tarifguard:ci    done
```

**Interpretation.** Distribution is reproducible from source on every push to `main`: the
four services and three apps each produce an independent image, so the "independently deployable
containers" property is proven by the pipeline, not asserted. The serving image is built
from the repo root because it vendors the sibling `ingestion` package (the canonical
`TariffRecord` + embedder), keeping one model end-to-end. These CI images are built and
tagged in the runner only: `ghcr.io/tarifhub/*` is the intended registry, and the
automated GHCR push is decided but not yet wired
([ADR-010](../adr/010-github-actions-devsecops.md)), which is why the Kubernetes
evidence below imports locally built images (`k3d image import`) instead of pulling
from a registry.

This image build is one stage of the wider CI/CD and quality-gate machinery that governs the
changes written with coding agents: lint and tests, the determinism boundary tests, secrets and vulnerability
scans, and the anchor ratchet. That machinery and the `/ship` pipeline of the inherited base it sat
inside are described in the inherited base's method chapter (commit `530f850`);
the current workflow (one ticket, one draft pull request, merged by Erhan) is in `AGENTS.md`.

## Evidence 2: the full stack runs under Compose

Removed 2026-12-13.

`docker compose -f docker-compose.yml --profile services --profile apps up -d` brings up eight
independent containers. This root compose is the lighter local-development profile: it carries no
ingestion or batch service, and its Postgres starts schema-empty (`db/schema.sql` plus
`db/migrations/001_init.sql`, DDL only, zero seeded rows), so it proves the deployment topology,
not data serving. `db` and `minio` report `healthy`, and the L1 serving container answers `/health`
over HTTP.

![docker compose ps: eight independent tarifhub containers running, with a live serving smoke and point-read latency](../img/compose-ps.png)

```text
SERVICE        IMAGE                    STATUS          PORTS
db             pgvector/pgvector:pg16   Up (healthy)    0.0.0.0:5432->5432/tcp
serving        tarifhub-serving         Up              0.0.0.0:8000->8000/tcp
mcp            tarifhub-mcp             Up              0.0.0.0:8090->8090/tcp
intelligence   tarifhub-intelligence    Up              0.0.0.0:8070->8070/tcp
tarifguard     tarifhub-tarifguard      Up              0.0.0.0:3000->3000/tcp
kassenflow     tarifhub-kassenflow      Up              0.0.0.0:3001->3001/tcp
meldepilot     tarifhub-meldepilot      Up              0.0.0.0:3002->3002/tcp
minio          minio/minio:latest       Up (healthy)    0.0.0.0:9000-9001->9000-9001/tcp
```

**Interpretation.** This is the "runnable via Compose" topology proof: the module
boundaries from the building-block view are visible as eight running containers with
distinct ports. Data serving is proved separately, against a serving instance backed by a
Postgres populated with the 11 653 full-corpus frozen rows: a DB seeded through the
`deploy/docker-compose.yml` batch write-back loop (`--profile batch` with the e5 1024-dim
embedder writing to Postgres; at the time through an `INGEST_BATCH_DB_URL` override, which the e5
overlay's own Postgres URL has since replaced) run over the full corpus, or a host-run full
ingestion. There `serving` returns a real frozen record verbatim (`EAL/1000`, `tax_points "76.5"`,
trilingual designation) at p95 = 15.8 ms over 200 warm point reads, inside the NFR-4 target of
200 ms. Semantic search returns HTTP 501 whenever the serving container's embedder dimension does
not match the `vector(1024)` column: honest unavailability, never a faked ranking (NFR-1). The
opt-in e5 overlay capture of 2026-07-03 now demonstrates the live HTTP 200 search path under
Compose (`hématocrite` ranking `1372.01` then `1375`, [live compose smoke](../evidence/2026-07-03-live-compose-smoke.md#4-live-semantic-ranking-first-http-200-search-under-compose)); the default stack keeps
failing closed with 501 by design. Latency
is a host-loopback measurement on a single replica, not a load test. It bounds the single-record
path, not concurrency.

## Evidence 3: the chart deploys on Kubernetes (k3d)

Removed 2026-12-13.

The Helm chart `deploy/helm/tarifhub` comprises:

- a `Chart.yaml`
- a `values.yaml` whose top-level keys are the sub-systems (`ingestion`, `serving`, `mcp`, `intelligence`, `tarifguard`, plus `kassenflow`/`meldepilot` shipped `enabled: false`)
- a Deployment plus Service template per long-running sub-system under `templates/`
- the ingestion split into the **review API** (a Deployment plus Service) and the **batch** pipeline (a separate run-to-completion Job, or a CronJob when `ingestion.batch.schedule` is set), so the two ingestion workloads are modelled honestly rather than as one perpetually-restarting Deployment
- an in-cluster `postgres` Deployment with its `db-secret`
- an `ingress` fronting the platform hosts
- and per-sub-system `replicas`, `resources` and image settings.

`helm lint`
passes and `helm template` renders the intended kinds, a Job for the batch alongside the review
Deployment plus Service:

```text
$ helm lint deploy/helm/tarifhub
1 chart(s) linted, 0 chart(s) failed

$ helm template tarifhub deploy/helm/tarifhub | grep '^kind:' | sort | uniq -c
   6 kind: Deployment
   1 kind: Ingress
   1 kind: Job
   1 kind: PersistentVolumeClaim
   1 kind: Secret
   6 kind: Service
```

**Interpretation.** The six Deployments are the long-running services (`serving` and
`intelligence` and `tarifguard` at two replicas, `mcp` and `postgres` and the ingestion
**review API** at one). The single Job is the run-to-completion ingestion **batch**. The six
Services front the long-running workloads only (the batch Job has none). This is confirmed by
the live capture below, where the review API runs `1/1` and the batch reports `Completed`, with
none of the earlier single-Deployment `0/1`.

### Live k3d deployment (recaptured 2026-06-30, current chart)

A throwaway k3d cluster, the locally built images imported (`k3d image import`), then
`helm install` with value overrides for the local offline run: the chart image repositories
pointed at those images, `ingestion.env.TARIFHUB_DB_URL` set to a pod-local SQLite mirror with
the stub embedder, and the batch pointed at the bundled SL sample (`ingestion.batch.system=SL`),
the same offline path the Compose batch below uses, since the in-cluster Postgres + pgvector
path needs the 1024-dim e5 embedder. The chart's Postgres still starts schema-empty here, so
this is a topology and lifecycle proof, the data-serving proof being the populated-DB serving run
in Evidence 2 (a Postgres seeded through the `deploy/docker-compose.yml` batch write-back loop or a
full ingestion run, not a schema-empty bring-up). The live state:

```text
$ kubectl get pods
NAME                                     READY   STATUS      RESTARTS   AGE
tarifhub-ingestion-54d4d4fb9d-mhcbr      1/1     Running     0          44s
tarifhub-ingestion-batch-wrkwg           0/1     Completed   0          44s
tarifhub-intelligence-67db88f8cb-84xsf   1/1     Running     0          44s
tarifhub-intelligence-67db88f8cb-s876s   1/1     Running     0          44s
tarifhub-mcp-86869967b7-4k4nq            1/1     Running     0          44s
tarifhub-postgres-749d46bdb5-4hgmm       1/1     Running     0          44s
tarifhub-serving-595b7f5f8f-hw4pq        1/1     Running     0          44s
tarifhub-serving-595b7f5f8f-jjh2k        1/1     Running     0          44s
tarifhub-tarifguard-6ccc45788f-55gp6     1/1     Running     0          44s
tarifhub-tarifguard-6ccc45788f-w588z     1/1     Running     0          44s

$ kubectl get jobs
NAME                       STATUS     COMPLETIONS   DURATION   AGE
tarifhub-ingestion-batch   Complete   1/1           3s         44s

$ kubectl get deploy
NAME                    READY   UP-TO-DATE   AVAILABLE   AGE
tarifhub-ingestion      1/1     1            1           44s
tarifhub-intelligence   2/2     2            2           44s
tarifhub-mcp            1/1     1            1           44s
tarifhub-postgres       1/1     1            1           44s
tarifhub-serving        2/2     2            2           44s
tarifhub-tarifguard     2/2     2            2           44s

$ kubectl logs job/tarifhub-ingestion-batch
{"system": "SL", "path": "/app/sample-data/input/bag_epl_sample.ndjson", "refill": false, "processed": 3, "frozen": 3, "skipped_existing": 0, "flagged_for_review": 0, "parse_failures": 0}
```

**Interpretation.** The post-split topology is live on real Kubernetes, with no long-running
ingestion Deployment stuck at `0/1 Running`. The ingestion **review API** is a long-running
Deployment at `1/1` (its `/health` readiness probe passing), and the ingestion **batch** is a
`Job` that ran to completion (`Complete 1/1`, the pod `Completed`, its log showing 3 of 3
bundled SL records frozen and exit 0). The read/serve sub-systems (serving and intelligence and
tarifguard at two replicas, `mcp` at one) and Postgres are all `Running`. Modelling the
run-to-completion batch as a Job rather than a Deployment is the crit-17 fix the
[ADR-009 addendum](../adr/009-docker-kubernetes-helm.md) records, and the chart deploys every
enabled workload as an independent, individually-scaled workload on real Kubernetes.

### The dual ingestion model runs under Compose (2026-06-19)

`deploy/docker-compose.yml` runs the two ingestion workloads from the current image. The
**review API** is a healthy long-running service (the console's `INGEST_BASE_URL` target). The
**batch** runs to completion and exits. Verbatim:

```text
# review API: long-running, healthy
$ docker compose -f deploy/docker-compose.yml --profile app ps db ingestion
SERVICE     IMAGE                    STATUS                    PORTS
db          pgvector/pgvector:pg16   Up (healthy)              0.0.0.0:5432->5432/tcp
ingestion   tarifhub-ingestion       Up (healthy)              0.0.0.0:8000->8000/tcp

$ curl -s localhost:8000/health        -> {"status":"ok","service":"tarifhub-ingest","version":"0.1.0"}
$ curl -s localhost:8000/review/queue  -> []      # crit-16 endpoint live; empty, nothing flagged

# batch: run-to-completion, exits 0 (NOT a long-running service)
$ docker compose -f deploy/docker-compose.yml --profile batch run --rm ingestion-batch
{"system": "SL", "path": ".../bag_epl_sample.ndjson", "processed": 3, "frozen": 3,
 "skipped_existing": 0, "flagged_for_review": 0, "parse_failures": 0}
$ echo $?   ->  0
```

**Interpretation.** One image, two runtime shapes: with its default CMD it is the long-running
review API (`Up (healthy)`, serving `/review/queue`). With the CLI command it harmonises and
freezes three SL records and exits `0`. That is precisely why Helm models them as a Deployment
plus a Job: a Deployment keeps the process alive and restarts it (right for the API, wrong for
a batch), a Job runs once to completion (right for the batch). The batch here writes the
offline SQLite mirror with the bundled stub embedder. The shared-Postgres path needs the e5
(1024-dim) embedder, matching the search note in Evidence 2.

### The full loop runs live under Compose with the e5 overlay (2026-07-03)

Under the opt-in e5 overlay the whole read-and-write loop ran live end to end on the real
Postgres + pgvector engine, captured verbatim in
[../evidence/2026-07-03-live-compose-smoke.md](../evidence/2026-07-03-live-compose-smoke.md). A
healthy four-container stack (`db`, `ingestion`, `serving`, `tarifguard`, all `healthy`) served a
full in-container EAL ingest (the full 1 279-record source frozen and served in about 273 s, the
first record on the API after 60 s while the batch still ran, NFR-5), the first HTTP 200 semantic
search under Compose (the FR query `hématocrite` ranked `1372.01` then `1375`, matching the
recorded-fixture ranks), and the human-review write-back loop (a flagged SL record approved through
the ingestion review API, the queue shrinking 19 to 18, the serving read moving from immutable v1
to a new immutable v2 with a new `record_hash`, v1 never mutated). Read latency on this stack was
p95 170.6 ms for the search leg (each request embedding its query with e5 on CPU in the container)
and p95 6.5 ms for the point read (NFR-4), both host-loopback single-replica warm-request
measurements, not load tests.

```text
$ docker compose -f deploy/docker-compose.yml -f deploy/docker-compose.e5.yml --profile app ps
db          pgvector/pgvector:pg16   Up (healthy)
ingestion   tarifhub-ingestion       Up (healthy)
serving     deploy-serving           Up (healthy)
tarifguard  deploy-tarifguard        Up (healthy)

$ curl -s 'http://localhost:8001/api/v1/search?q=h%C3%A9matocrite&limit=5'
{"rank":1,"tariff_code":"1372.01", ...}
{"rank":2,"tariff_code":"1375", ...}
```

One honest limitation from this capture, the mixed-corpus HNSW small-limit ranking behaviour, is
recorded in the risk register ([§11](11-risks-technical-debt.md)): the EAL-only eval figures are
unaffected. A scope note on CI: the CI images job builds the default images only (`WITH_E5=0`),
so the `WITH_E5=1` build path and the overlay are verified by this recorded manual capture, not
by a CI job.

## Production target

Removed 2026-12-13: not pursued in the CAS project.

The hosting target is Switzerland for data residency ([ADR-012](../adr/012-data-residency-llm-region.md)).
k3d is the local CAS proof and a managed Swiss Kubernetes (Exoscale/Infomaniak) is the
production target ([ADR-009](../adr/009-docker-kubernetes-helm.md)). The demo defaults
(in-cluster Postgres, plaintext secret) are explicitly dev-only and called out in the chart
values for production override.
