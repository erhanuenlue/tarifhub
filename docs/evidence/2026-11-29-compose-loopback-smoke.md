# Compose loopback binding and local credentials: live smoke

Runtime capture behind the [arc42 §7 Deployment view](../arc42/07-deployment-view.md#loopback-binding-and-local-credentials)
for issue #75: every published Compose port binds to `127.0.0.1`, and the local Postgres and MinIO
credentials come from one set of variables (`TARIFHUB_PG_USER`, `TARIFHUB_PG_PASSWORD`,
`TARIFHUB_PG_DB`, `TARIFHUB_MINIO_ROOT_USER`, `TARIFHUB_MINIO_ROOT_PASSWORD`). Capture date
2026-11-29, times in UTC, on the branch `fix/compose-loopback-credentials` with its Compose and
serving Dockerfile changes.

Measurement machine: Docker Desktop on macOS (Docker Engine 29.9.3, Docker Compose 5.7.0, arm64
Linux containers). The host's non-loopback address is its `en0` LAN address, written `<en0>` below.
The macOS application firewall was disabled, so a refused connection on `<en0>` means that nothing
listens on that address.

Credentials: the two passwords were generated fresh for this run (`openssl rand -hex 16`, 32
hex characters, URL-safe), kept in a private scratch file outside the repository and exported in
the shell. They appear in no output below; their occurrences in every captured log, response and
container log were counted, and the count was 0. Every command passed an empty `--env-file`
(written `<empty>`), so nothing was read from a `.env` file. The deploy run used the non-default
names `smoke75` for `TARIFHUB_PG_USER` and `TARIFHUB_PG_DB`, so any consumer still hard-coding
`tarifhub` would have failed to connect; the root-file run used the defaults. The run was scripted,
one raw log per step; the blocks below are taken from those logs, with command lines written in
their interactive form, Compose progress lines left out, JSON responses condensed to the fields
shown and long scratch paths shortened.

## 1. Configuration checks before any container ran

An unset password stops `config` and `up` with the message, for each file:

```text
$ docker compose -p unsetcheck --env-file <empty> -f docker-compose.yml config
error while interpolating services.db.environment.POSTGRES_PASSWORD: required variable TARIFHUB_PG_PASSWORD is missing a value: set it in the shell or .env, URL-safe (see the header of docker-compose.yml)
error while interpolating services.minio.environment.MINIO_ROOT_PASSWORD: required variable TARIFHUB_MINIO_ROOT_PASSWORD is missing a value: set it in the shell or .env, at least 8 characters (see the header of docker-compose.yml)
error while interpolating services.serving.environment.TARIFHUB_DB_URL: required variable TARIFHUB_PG_PASSWORD is missing a value: set it in the shell or .env, URL-safe (see the header of docker-compose.yml)
exit=1
```

The same exit 1 and messages came from `--profile services --profile apps up --dry-run` on the root
file, from `config` and `--profile app up --dry-run` on `deploy/docker-compose.yml`, and from
`up --dry-run db` through the verification overlay. Compose interpolates every service, inactive
profiles included: with only `TARIFHUB_PG_PASSWORD` set, the deploy file still stops on MinIO,
which sits in the inactive `objects` profile:

```text
$ docker compose -p unsetcheck --env-file <empty> -f deploy/docker-compose.yml config
error while interpolating services.minio.environment.MINIO_ROOT_PASSWORD: required variable TARIFHUB_MINIO_ROOT_PASSWORD is missing a value: set it in the shell or an env file, at least 8 characters (see the header of deploy/docker-compose.yml)
exit=1
```

With the values set, `docker compose config --format json` was read for every file and profile. A
script printed only the port fields (the rendered config carries the passwords): 41 published port
entries, every one with `host_ip` `127.0.0.1`.

| File and profiles | Entries | Published ports |
|---|---|---|
| `docker-compose.yml` | 3 | db 127.0.0.1:5432->5432, minio 127.0.0.1:9000->9000, minio 127.0.0.1:9001->9001 |
| `docker-compose.yml --profile services` | 5 | db 127.0.0.1:5432->5432, intelligence 127.0.0.1:8070->8070, minio 127.0.0.1:9000->9000, minio 127.0.0.1:9001->9001, serving 127.0.0.1:8000->8000 |
| `docker-compose.yml --profile apps` | 7 | db 127.0.0.1:5432->5432, kassenflow 127.0.0.1:3001->3001, mcp 127.0.0.1:8090->8090, meldepilot 127.0.0.1:3002->3002, minio 127.0.0.1:9000->9000, minio 127.0.0.1:9001->9001, tarifguard 127.0.0.1:3000->3000 |
| `docker-compose.yml --profile services --profile apps` | 9 | db 127.0.0.1:5432->5432, intelligence 127.0.0.1:8070->8070, kassenflow 127.0.0.1:3001->3001, mcp 127.0.0.1:8090->8090, meldepilot 127.0.0.1:3002->3002, minio 127.0.0.1:9000->9000, minio 127.0.0.1:9001->9001, serving 127.0.0.1:8000->8000, tarifguard 127.0.0.1:3000->3000 |
| `deploy/docker-compose.yml` | 1 | db 127.0.0.1:5432->5432 |
| `deploy/docker-compose.yml --profile app` | 4 | db 127.0.0.1:5432->5432, ingestion 127.0.0.1:8000->8000, serving 127.0.0.1:8001->8000, tarifguard 127.0.0.1:3000->3000 |
| `deploy/docker-compose.yml --profile batch` | 1 | db 127.0.0.1:5432->5432 |
| `deploy/docker-compose.yml --profile objects` | 3 | db 127.0.0.1:5432->5432, minio 127.0.0.1:9000->9000, minio 127.0.0.1:9001->9001 |
| `deploy/docker-compose.yml` + e5 overlay `--profile app` | 4 | db 127.0.0.1:5432->5432, ingestion 127.0.0.1:8000->8000, serving 127.0.0.1:8001->8000, tarifguard 127.0.0.1:3000->3000 |
| `deploy/docker-compose.yml` + e5 + verification overlay `--profile app --profile batch` | 4 | db 127.0.0.1:55432->5432, ingestion 127.0.0.1:18000->8000, serving 127.0.0.1:18001->8000, tarifguard 127.0.0.1:3000->3000 |

Control: the same extraction on the `main` version of `docker-compose.yml` (both profiles) shows the
earlier state, every port without a host address, which Docker publishes on all interfaces:

```text
db host_ip=<all interfaces> 5432
intelligence host_ip=<all interfaces> 8070
kassenflow host_ip=<all interfaces> 3001
mcp host_ip=<all interfaces> 8090
meldepilot host_ip=<all interfaces> 3002
minio host_ip=<all interfaces> 9000
minio host_ip=<all interfaces> 9001
serving host_ip=<all interfaces> 8000
tarifguard host_ip=<all interfaces> 3000
```

The credential wiring as rendered, passwords masked by the script:

```text
## credential wiring: docker-compose.yml --profile services --profile apps
  db               POSTGRES_DB=tarifhub
  db               POSTGRES_PASSWORD=<TARIFHUB_PG_PASSWORD>
  db               POSTGRES_USER=tarifhub
  db               healthcheck=['CMD-SHELL', 'pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}']
  minio            MINIO_ROOT_PASSWORD=<TARIFHUB_MINIO_ROOT_PASSWORD>
  minio            MINIO_ROOT_USER=tarifhub
  serving          TARIFHUB_DB_URL=postgresql://tarifhub:<TARIFHUB_PG_PASSWORD>@db:5432/tarifhub

## credential wiring: deploy/docker-compose.yml --profile app --profile batch --profile objects
  db               POSTGRES_DB=tarifhub
  db               POSTGRES_PASSWORD=<TARIFHUB_PG_PASSWORD>
  db               POSTGRES_USER=tarifhub
  db               healthcheck=['CMD-SHELL', 'pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}']
  ingestion        TARIFHUB_DB_URL=postgresql://tarifhub:<TARIFHUB_PG_PASSWORD>@db:5432/tarifhub
  ingestion-batch  TARIFHUB_DB_URL=sqlite:////data/tarifhub.db
  minio            MINIO_ROOT_PASSWORD=<TARIFHUB_MINIO_ROOT_PASSWORD>
  minio            MINIO_ROOT_USER=tarifhub
  serving          TARIFHUB_DB_URL=postgresql://tarifhub:<TARIFHUB_PG_PASSWORD>@db:5432/tarifhub

## credential wiring: deploy/docker-compose.yml deploy/docker-compose.e5.yml deploy/docker-compose.verify.yml --profile app --profile batch
  db               POSTGRES_DB=tarifhub
  db               POSTGRES_PASSWORD=<TARIFHUB_PG_PASSWORD>
  db               POSTGRES_USER=tarifhub
  db               healthcheck=['CMD-SHELL', 'pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}']
  ingestion        TARIFHUB_DB_URL=postgresql://tarifhub:<TARIFHUB_PG_PASSWORD>@db:5432/tarifhub
  ingestion-batch  TARIFHUB_DB_URL=postgresql://tarifhub:<TARIFHUB_PG_PASSWORD>@db:5432/tarifhub
  serving          TARIFHUB_DB_URL=postgresql://tarifhub:<TARIFHUB_PG_PASSWORD>@db:5432/tarifhub
```

A search of the four Compose files and the serving Dockerfile for the old literals
(`tarifhub:tarifhub`, `tarifhub-dev`) found no match, and no password variable in the Compose files
has a `:-` default.

## 2. Deploy stack, app profile: boot and healthy

The run used the e5 overlay, as the 2026-07-03 capture did: the review write-back re-embeds the
record, and the offline 16-dim stub cannot be written to the Postgres `vector(1024)` column. A
scratch overlay, not part of the repository, set two things: an own image tag for ingestion (the
base file names `tarifhub-ingestion`, so a build would otherwise retag the developer's image), and
the console's host port. Host port 3000 was held by an unrelated process on this machine (a
development server of another project), so the console was published on `127.0.0.1:13000` for this
run only; the shipped binding `127.0.0.1:3000:3000` is the one shown in section 1.

```text
$ export TARIFHUB_PG_USER=smoke75 TARIFHUB_PG_DB=smoke75     # plus the two fresh passwords
$ S=(-p tarifhub-smoke75 --env-file <empty> -f deploy/docker-compose.yml
     -f deploy/docker-compose.e5.yml -f <scratch overlay> --profile app)
$ docker compose "${S[@]}" config --volumes
tarifhub-pgdata
  top-level volume tarifhub-pgdata: name=tarifhub-smoke75_tarifhub-pgdata external=False
$ docker compose "${S[@]}" build ingestion serving tarifguard          # 22:40:35Z to 22:44:32Z
$ docker compose "${S[@]}" up -d --no-build --wait
up exit=0 after 18 s
$ docker compose "${S[@]}" ps
NAME                  IMAGE                         COMMAND                  SERVICE      CREATED          STATUS                    PORTS
tarifhub-db           pgvector/pgvector:pg16        "docker-entrypoint.s…"   db           18 seconds ago   Up 17 seconds (healthy)   127.0.0.1:5432->5432/tcp
tarifhub-ingestion    tarifhub-smoke75-ingestion    "uvicorn tarifhub_in…"   ingestion    18 seconds ago   Up 11 seconds (healthy)   127.0.0.1:8000->8000/tcp
tarifhub-serving      tarifhub-smoke75-serving      "uvicorn tarifhub_se…"   serving      18 seconds ago   Up 11 seconds (healthy)   127.0.0.1:8001->8000/tcp
tarifhub-tarifguard   tarifhub-smoke75-tarifguard   "docker-entrypoint.s…"   tarifguard   17 seconds ago   Up 5 seconds (healthy)    127.0.0.1:13000->3000/tcp
```

Before `up`, no container with the files' fixed names existed and ports 5432, 8000, 8001 and 13000
were free. The PORTS column carries no `0.0.0.0` or `[::]` entry. The db healthcheck as stored on
the container, expanded by the container's shell, and its last probe:

```text
["CMD-SHELL","pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}"]
0 /var/run/postgresql:5432 - accepting connections
```

## 3. Health, the console page and reads through the console

```text
$ curl -s http://127.0.0.1:8000/health
{"status":"ok","service":"tarifhub-ingest","version":"0.1.0"}  -> HTTP 200
$ curl -s http://127.0.0.1:8001/health
{"status":"ok"}  -> HTTP 200
$ curl -s http://127.0.0.1:13000/
HTTP 200, 14961 bytes
<title>TarifGuard Console</title>
```

The bundled sample cannot supply a review item: `POST /ingest/sample` answered 404 on this image
(finding 2 in section 9), and offline it freezes 8 records and flags none. One frozen, flagged
fixture record was therefore inserted from the host over the published loopback port, built like
the fixture of the review tests (`services/ingestion/tests/test_review_api.py`): `EAL/0010.00`, not a
real AL position, confidence 0.71, frozen by the package's own `freeze()` and stored through
`TariffRepository.add` (INSERT only) without an embedding. `ANTHROPIC_API_KEY` was unset in the
ingestion container (presence check), so the pipeline could make no AI call, and the console's
explain route was not used.

```text
$ (cd services/ingestion && TARIFHUB_DB_URL=postgresql://$TARIFHUB_PG_USER:<pw>@127.0.0.1:5432/$TARIFHUB_PG_DB uv run --no-sync python seed_flagged.py)
{"stored": true, "tariff_system": "EAL", "tariff_code": "0010.00", "version": 1, "requires_review": true, "harmonization_confidence": 0.71, "record_hash": "230a78f5b917582f97d32434d9d7cb496d91149c2ffa96867df838a7d9544929"}

$ curl -s 'http://127.0.0.1:13000/api/tariffs?limit=50'
HTTP 200
1 records: EAL/0010.00 v1
$ curl -s http://127.0.0.1:13000/api/review          # the queue, proxied to ingestion GET /review/queue
HTTP 200
1 queue item(s)
  {"tariff_system": "EAL", "tariff_code": "0010.00", "version": 1, "record_hash": "230a78f5b917582f97d32434d9d7cb496d91149c2ffa96867df838a7d9544929", "confidence": 0.71, "flagged_reason": "harmonization_confidence 0.71 < 0.85"}
```

(JSON responses condensed to the fields shown.)

## 4. Review round trip through the console

```text
$ curl -s http://127.0.0.1:8000/tariffs/0010.00                       # ingestion, BEFORE
{"tariff_system": "EAL", "tariff_code": "0010.00", "version": 1, "requires_review": true, "harmonization_confidence": 0.71, "record_hash": "230a78f5b917582f97d32434d9d7cb496d91149c2ffa96867df838a7d9544929"}

$ curl -s -X POST http://127.0.0.1:13000/api/review -H 'content-type: application/json' -d '{"tariff_system":"EAL","tariff_code":"0010.00","record_hash":"230a78f5b917582f97d32434d9d7cb496d91149c2ffa96867df838a7d9544929","action":"approve","reviewer":"smoke75","note":"compose loopback smoke 2026-11-29"}'
HTTP 200
{"ok": true, "tariff_system": "EAL", "tariff_code": "0010.00", "action": "approve", "frozen": true, "version": 2, "record_hash": "39eb2d61956b764e7b6fd05c2775886bdd6e9dfb48e272ba773649ed32bad702", "message": "Approved the proposal verbatim and froze v2."}

$ curl -s http://127.0.0.1:8000/tariffs/0010.00                       # ingestion, AFTER
{"tariff_system": "EAL", "tariff_code": "0010.00", "version": 2, "requires_review": false, "harmonization_confidence": 1.0, "record_hash": "39eb2d61956b764e7b6fd05c2775886bdd6e9dfb48e272ba773649ed32bad702"}
$ curl -s http://127.0.0.1:13000/api/review                         # console queue, AFTER
0 queue item(s)
$ curl -s http://127.0.0.1:8001/api/v1/tariffs/EAL/0010.00            # serving, AFTER
{"tariff_system": "EAL", "tariff_code": "0010.00", "version": 2, "requires_review": false, "harmonization_confidence": 1.0, "record_hash": "39eb2d61956b764e7b6fd05c2775886bdd6e9dfb48e272ba773649ed32bad702"}

# every version of the key, from ingestion GET /tariffs:
  EAL 0010.00 v1 requires_review=True 230a78f5b917582f97d32434d9d7cb496d91149c2ffa96867df838a7d9544929
  EAL 0010.00 v2 requires_review=False 39eb2d61956b764e7b6fd05c2775886bdd6e9dfb48e272ba773649ed32bad702
```

| Read | Version | `requires_review` | `record_hash` |
|---|---|---|---|
| ingestion `GET /tariffs/0010.00`, before | 1 | true | `230a78f5…44929` |
| console `POST /api/review` (approve) result | 2 | | `39eb2d61…ad702` |
| ingestion `GET /tariffs/0010.00`, after | 2 | false | `39eb2d61…ad702` |
| serving `GET /api/v1/tariffs/EAL/0010.00`, after | 2 | false | `39eb2d61…ad702` |

The console forwarded the decision to the ingestion review API (`INGEST_BASE_URL`), which froze a
new immutable version; version 1 is still stored unchanged. Read afterwards from the host over
`localhost:5432` with the composed URL, Postgres reported user `smoke75`, database `smoke75`, 2
tariff rows and 1 audit row (the approval; the fixture insert writes none), and a wrong password
was rejected:

```text
  ('smoke75', 'smoke75', 2, 1) server addr 127.0.0.1
  rejected: connection failed: connection to server at "127.0.0.1", port 5432 failed: FATAL:  password authentication failed for user "smoke75"
```

Container logs: 0 occurrences of either password in `tarifhub-db`, `tarifhub-ingestion`,
`tarifhub-serving` and `tarifhub-tarifguard`, and 0 HTTP 5xx lines in ingestion and serving.

## 5. Loopback only, per port

Each published port was probed with a TCP connect (`nc -z -G 3`) on `127.0.0.1` and on `<en0>`.
First a control, to show that the check tells the two bindings apart: a throwaway HTTP server on
an empty directory, bound once to `0.0.0.0` and once to `127.0.0.1`.

| Port | Listener | `127.0.0.1` | `<en0>` |
|---|---|---|---|
| 18998 | control, bound to `0.0.0.0` | connects | connects (exposed) |
| 18997 | control, bound to `127.0.0.1` | connects | Connection refused |
| 5432 | deploy `db` | connects | Connection refused |
| 8000 | deploy `ingestion` review API | connects | Connection refused |
| 8001 | deploy `serving` | connects | Connection refused |
| 13000 | deploy `tarifguard` (3000 in the shipped file) | connects | Connection refused |
| 5432 | root `db` | connects | Connection refused |
| 9000 | root `minio` S3 API | connects | Connection refused |
| 9001 | root `minio` console | connects | Connection refused |
| 8000 | root `serving` (`services` profile) | connects | Connection refused |
| 8070 | root `intelligence` (`services` profile) | connects | Connection refused |
| 55432 | verification overlay `db` | connects | Connection refused |

Over HTTP the same split: `127.0.0.1` answered 200 on 8000, 8001 and 13000, while `<en0>` gave
`curl: (7) Failed to connect ... Couldn't connect to server`. `[::1]` is not published either
(`curl: (7)` on 8000 and 8001); clients that resolve `localhost` fall back to `127.0.0.1`
(`curl http://localhost:8001/health` and `http://localhost:13000/` answered 200, and psycopg
reached Postgres through `localhost:5432` at `127.0.0.1`). Ports 3000, 3001, 3002 and 8090 (the
root `apps` profile and the console's shipped port) were not brought up; their binding is the
static one in section 1.

## 6. Root file: default stack and services profile

```text
$ R=(-p tarifhub-smoke75root --env-file <empty> -f docker-compose.yml)   # default names, fresh passwords
$ docker compose "${R[@]}" --profile services config --volumes
tarifhub-db-data
tarifhub-minio-data
  top-level volume tarifhub-db-data: name=tarifhub-smoke75root_tarifhub-db-data external=False
  top-level volume tarifhub-minio-data: name=tarifhub-smoke75root_tarifhub-minio-data external=False
$ docker compose "${R[@]}" up -d --wait                                 # default: db + minio
up exit=0 after 6 s
NAME             IMAGE                    COMMAND                  SERVICE   CREATED         STATUS                   PORTS
tarifhub-db      pgvector/pgvector:pg16   "docker-entrypoint.s…"   db        6 seconds ago   Up 5 seconds (healthy)   127.0.0.1:5432->5432/tcp
tarifhub-minio   minio/minio:latest       "/usr/bin/docker-ent…"   minio     6 seconds ago   Up 5 seconds (healthy)   127.0.0.1:9000-9001->9000-9001/tcp
$ docker compose "${R[@]}" --profile services up -d --build --wait      # adds serving + intelligence
up exit=0 after 10 s
NAME                    IMAGE                               COMMAND                  SERVICE        CREATED          STATUS                    PORTS
tarifhub-db             pgvector/pgvector:pg16              "docker-entrypoint.s…"   db             16 seconds ago   Up 15 seconds (healthy)   127.0.0.1:5432->5432/tcp
tarifhub-intelligence   tarifhub-smoke75root-intelligence   "uvicorn tarifiq.mai…"   intelligence   1 second ago     Up Less than a second     127.0.0.1:8070->8070/tcp
tarifhub-minio          minio/minio:latest                  "/usr/bin/docker-ent…"   minio          16 seconds ago   Up 15 seconds (healthy)   127.0.0.1:9000-9001->9000-9001/tcp
tarifhub-serving        tarifhub-smoke75root-serving        "uvicorn tarifhub_se…"   serving        1 second ago     Up Less than a second     127.0.0.1:8000->8000/tcp

$ curl -s http://127.0.0.1:8000/health
{"status":"ok"}  -> HTTP 200
$ curl -s 'http://127.0.0.1:8000/api/v1/tariffs?limit=5'      # schema-empty Postgres, composed URL authenticates
[]  -> HTTP 200
$ curl -s http://127.0.0.1:8070/health
{"status":"ok","service":"tarifiq","version":"0.1.0"}  -> HTTP 200
$ curl -s http://127.0.0.1:9000/minio/health/live
HTTP 200
$ curl -s http://127.0.0.1:9001/                               # MinIO console
HTTP 200
```

`db` and `minio` reached `healthy`; `serving` and `intelligence` carry no healthcheck in this file
and answered `/health` with 200. Container logs held 0 occurrences of either password.

## 7. Container-to-host access through host.docker.internal

The root file's app sub-systems default to `SERVING_BASE_URL=http://host.docker.internal:8000`
(`extra_hosts: host.docker.internal:host-gateway`). Probed from inside `tarifhub-intelligence`, one of
those containers, where `host.docker.internal` resolved to `192.168.65.254`:

```text
## T1: in-compose serving (127.0.0.1:8000 on the host) via http://host.docker.internal:8000/health
  HTTP 200 {"status":"ok"}
## T4: published Postgres (127.0.0.1:5432 on the host) via host.docker.internal:5432
  TCP connect succeeded
## for comparison, container to container: http://serving:8000/health
  HTTP 200 {"status":"ok"}

## stop the in-compose serving so a host-run serving can take port 8000
## T2: $ TARIFHUB_DB_URL=sqlite:///<scratch>/host-serving.db scripts/run_serving.sh   (as documented: --host 0.0.0.0)
  listener: python3.1 25301 *:8000
  listener: python3.1 25303 *:8000
  HTTP 200 {"status":"ok"}
| 8000  | host-run serving, run_serving.sh as is | 127.0.0.1: connects      | <en0>: CONNECTS (exposed) |

## T3: $ TARIFHUB_DB_URL=sqlite:///<scratch>/host-serving.db scripts/run_serving.sh --host 127.0.0.1
  listener: python3.1 25668 127.0.0.1:8000
  listener: python3.1 25678 127.0.0.1:8000
  HTTP 200 {"status":"ok"}
| 8000  | host-run serving, --host 127.0.0.1 | 127.0.0.1: connects      | <en0>: fails: Connection refused |
```

On Docker Desktop for Mac, `host.docker.internal` reaches ports published on `127.0.0.1`, so the
root apps keep reaching serving whether it runs in Compose (T1) or on the host through
`scripts/run_serving.sh` (T2). T2 also shows that the script itself listens on all interfaces; with
`--host 127.0.0.1` (T3) the containers still reach it and `<en0>` is refused. Linux Docker Engine
was not measured.

## 8. Verification overlay and the Postgres test legs

The overlay's documented flow, with the fresh passwords exported and `TARIFHUB_PG_TEST_URL`
composed from the same variables:

```text
$ V=(-p tarifhub-verify --env-file <empty> -f deploy/docker-compose.yml
     -f deploy/docker-compose.e5.yml -f deploy/docker-compose.verify.yml)
$ docker compose "${V[@]}" up -d --wait db
NAME                 IMAGE                    COMMAND                  SERVICE   CREATED         STATUS                   PORTS
tarifhub-verify-db   pgvector/pgvector:pg16   "docker-entrypoint.s…"   db        6 seconds ago   Up 5 seconds (healthy)   127.0.0.1:55432->5432/tcp
$ (cd services/ingestion && TARIFHUB_PG_TEST_URL="postgresql://${TARIFHUB_PG_USER:-tarifhub}:${TARIFHUB_PG_PASSWORD}@localhost:55432/${TARIFHUB_PG_DB:-tarifhub}" uv run --no-sync pytest -q)
  pytest exit=0
  junit: {'tests': '482', 'failures': '0', 'errors': '0', 'skipped': '2'} postgres-parameterised cases run: 142
$ (cd services/serving && TARIFHUB_PG_TEST_URL="postgresql://${TARIFHUB_PG_USER:-tarifhub}:${TARIFHUB_PG_PASSWORD}@localhost:55432/${TARIFHUB_PG_DB:-tarifhub}" uv run --no-sync pytest -q)
  pytest exit=0
  junit: {'tests': '151', 'failures': '0', 'errors': '0', 'skipped': '2'} postgres-parameterised cases run: 26
$ docker compose "${V[@]}" --profile app --profile batch down -v --remove-orphans
  left over: containers=[] volumes=[] networks=[]
```

The Postgres storage was tmpfs (no volume). The four skips are a case that needs a Linux file
system (both engines) and the SQLite legs of two pgvector-only tests; no Postgres leg was skipped.

## 9. Teardown, findings and limitations

Each stack was removed with `down -v --remove-orphans` on its own project, with the same profile
flags it was started with: the deploy run removed its four containers, its network and the volume
`tarifhub-smoke75_tarifhub-pgdata`; the root run removed its four containers, its network and the
volumes `tarifhub-smoke75root_tarifhub-db-data` and `tarifhub-smoke75root_tarifhub-minio-data`.
Afterwards no container, volume or network of the three projects remained, no listener was left on
the smoke's ports, and the unrelated containers on the machine kept running. The images built for
the smoke (project-prefixed tags) were then removed by name.

Findings and limitations, stated plainly:

1. The console ran on `127.0.0.1:13000`, not 3000, because port 3000 was taken by an unrelated
   process. The shipped `127.0.0.1:3000:3000` binding is verified statically (section 1), not live.
2. `POST /ingest/sample` answered 404 in the deploy image: the image copies the sample data to
   `/app/sample-data`, but the app looks under the installed package
   (`/opt/venv/lib/python3.12/sample-data/input`) unless `TARIFHUB_SAMPLE_DIR` is set, which
   `deploy/docker-compose.yml` does not do. This does not depend on this change and is not fixed
   here.
3. `scripts/run_serving.sh` listens on all interfaces (T2). It is outside the Compose scope of this
   change; T3 shows that `--host 127.0.0.1` keeps container access on Docker Desktop.
4. Reachability was measured from the host itself to its own `<en0>` address, not from another
   machine and not from the internet.
5. Container-to-host access was measured on Docker Desktop for Mac only; Linux Docker Engine was
   not measured.

## 10. Follow-up: the batch's database per mode

A later change on the same branch removed the last whole-URL override from the host,
`INGEST_BATCH_DB_URL`. In `deploy/docker-compose.yml` the batch's `TARIFHUB_DB_URL` is now the
fixed, credential-free `sqlite:////data/tarifhub.db`; only `deploy/docker-compose.e5.yml` points
the batch at Postgres (the only mode in which the 1024-dim vectors fit `vector(1024)`), with a URL
built from the same parts; the verification overlay no longer sets its own. Rendered with fresh
passwords (23:13 UTC), masked, and in variable form (`config --no-interpolate`):

```text
## base, --profile batch
  ingestion-batch TARIFHUB_DB_URL=sqlite:////data/tarifhub.db
## e5, --profile batch (interpolated, masked)
  ingestion-batch TARIFHUB_DB_URL=postgresql://tarifhub:<TARIFHUB_PG_PASSWORD>@db:5432/tarifhub
## e5, --profile batch (variable form)
  ingestion-batch TARIFHUB_DB_URL=postgresql://${TARIFHUB_PG_USER:-tarifhub}:${TARIFHUB_PG_PASSWORD:?set it in the shell or an env file, URL-safe (see the header of deploy/docker-compose.yml)}@db:5432/${TARIFHUB_PG_DB:-tarifhub}
## e5 + verification overlay, --profile batch (interpolated, masked)
  ingestion-batch TARIFHUB_DB_URL=postgresql://tarifhub:<TARIFHUB_PG_PASSWORD>@db:5432/tarifhub
## a host INGEST_BATCH_DB_URL (probe value) no longer reaches the batch:
  base: ingestion-batch TARIFHUB_DB_URL=sqlite:////data/tarifhub.db
  e5:   ingestion-batch TARIFHUB_DB_URL=postgresql://tarifhub:<TARIFHUB_PG_PASSWORD>@db:5432/tarifhub
```

One live e5 batch on the verification stack (tmpfs Postgres on `127.0.0.1:55432`), with the e5
ingestion image already present locally (`tarifhub-verify-ingestion`, built 2026-10-27 and not
rebuilt, so it predates later ingestion changes such as the AL workbook-text comparison;
`db/schema.sql` and the migrations are unchanged since then). The run therefore tests the Compose
wiring, not the current ingestion code:

```text
$ docker compose "${V[@]}" up -d --wait db
 Container tarifhub-verify-db Healthy
$ docker compose "${V[@]}" --profile batch run --rm ingestion-batch    # default command: the bundled SL sample
{"system": "SL", "path": "/app/sample-data/input/bag_epl_sample.ndjson", "refill": false, "processed": 3, "frozen": 3, "skipped_existing": 0, "flagged_for_review": 0, "parse_failures": 0}
batch exit=0 after 13 s
# read back from the host over 127.0.0.1:55432 with the URL composed from the same variables:
  system=SL rows=3 embedding_dims=1024..1024 with_embedding=3
  audit rows: 3
$ docker compose "${V[@]}" --profile app --profile batch down -v --remove-orphans
  left over: containers=[] volumes=[] networks=[]
```

The batch reached the db through the URL the e5 overlay builds from the parts and wrote 1024-dim
vectors; the db log held 0 occurrences of either password. Docker created the missing, empty bind
source `data/raw/bag/al` for the overlay's read-only mount; it was removed afterwards.
