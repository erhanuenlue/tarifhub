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

**Which Compose files each result used.** The Compose files went through three versions while
this page was written, so each result is evidence only for the version it ran with. The versions
are named by content; their commits are in the history of PR #82 (branch commits do not stay on
`main` after a squash merge, so this page cites none).

| Version | Compose files | Sections that ran with it |
|---|---|---|
| A, first | Every port on `127.0.0.1`, credentials from the five variables; the db healthcheck unquoted and over the Unix socket; the batch still accepting a whole `INGEST_BATCH_DB_URL` from the host; the root apps defaulting to `http://host.docker.internal:8000` | 1 to 9 (2026-11-29, 22:36 to 22:55) |
| B | A, with the batch's database fixed per mode: SQLite in the base file, Postgres built from the parts under the e5 overlay | 10 (23:13 to 23:17) |
| C, final | B, with the review fixes: the quoted TCP healthcheck, the name check before Postgres starts, the in-project serving and TarifIQ URLs of the root apps, and the e5 batch's own dependency on a healthy db | 11 (2026-11-29 23:58 to 2026-11-30 00:10); 12, the repeat of sections 2 to 5 for the deploy `app` stack (2026-11-30, 00:18 to 00:24); 13, both consoles on the shipped port 3000 (00:31 to 00:33) |

Version C is the one this page ships with. Read the earlier sections accordingly:

- Sections 1 to 9 do not show the quoted TCP healthcheck, the name check, the in-project serving
  URLs or the e5 batch's dependency: version A had none of them (section 12 repeats sections 2
  to 5 with the first two in place).
- Section 7 ran while the root apps used `host.docker.internal` by default. In version C that path
  is only the documented override for a host-run serving (`TARIFHUB_COMPOSE_SERVING_URL`), and on
  version C the override is shown by `docker compose config` only (section 11); that a container
  reaches a host-run serving through `host.docker.internal` rests on the version A run of section 7
  (T2 and T3). The in-project default was checked live in sections 11 and 13.
- Section 10's live e5 batch ran with version B on the verification stack, whose overlay supplied
  the batch's db dependency; the TCP healthcheck was not yet in place.
- The static checks of section 1 were repeated on version C (2026-11-30, 00:09 to 00:10): the
  unset passwords stop all six cases with the message, all 41 published port entries render with
  `host_ip` `127.0.0.1`, and no old literal or password default remains (not reprinted).
- On version C, section 11 repeated the live probes of the root file's 5432, 9000, 9001, 8000 and
  8070 and of the verification overlay's 55432, and probed live for the first time the root
  file's 8090, 3001 and 3002, the deploy file's MinIO (9000, 9001) and the verification overlay's
  18000 and 18001, which no earlier section had brought up. The deploy `app` stack (ingestion
  on 8000, serving on 8001, the console on 13000) was repeated on version C in section 12: its
  health checks, the console page and reads, the review round trip through the console with the
  read-back of the new version from ingestion and serving, and its port probes (sections 2 to 5),
  with the same results.
- In section 11, each live check ran with the service definition it tests already in its final
  form; later commits changed only other services or header comments.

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

Each port that was brought up in this run was probed with a TCP connect (`nc -z -G 3`) on
`127.0.0.1` and on `<en0>`; the coverage summary at the end of this section says which ports were
probed live (here or in sections 11 to 13) and which only statically. First a control, to show that the
check tells the two bindings apart: a throwaway HTTP server on an empty directory, bound once to
`0.0.0.0` and once to `127.0.0.1`.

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
root `apps` profile and the console's shipped port) were not brought up in this run; 3001, 3002
and 8090 were probed live later (section 11), and 3000 never was.

Coverage summary, per published port (static: `docker compose config` shows `host_ip`
`127.0.0.1`, section 1; live: `127.0.0.1` connects and `<en0>` refuses):

| File | Service | Host port | Static | Live |
|---|---|---|---|---|
| `docker-compose.yml` | `db` | 5432 | yes | yes (sections 5, 11) |
| `docker-compose.yml` | `minio` | 9000, 9001 | yes | yes (sections 5, 11) |
| `docker-compose.yml` | `serving` | 8000 | yes | yes (sections 5, 11) |
| `docker-compose.yml` | `intelligence` | 8070 | yes | yes (sections 5, 11) |
| `docker-compose.yml` | `mcp` | 8090 | yes | yes (section 11) |
| `docker-compose.yml` | `kassenflow` | 3001 | yes | yes (section 11) |
| `docker-compose.yml` | `meldepilot` | 3002 | yes | yes (section 11) |
| `docker-compose.yml` | `tarifguard` | 3000 | yes | yes (section 13) |
| `deploy/docker-compose.yml` | `db` | 5432 | yes | yes (sections 5, 12) |
| `deploy/docker-compose.yml` | `ingestion` | 8000 | yes | yes (sections 5, 12) |
| `deploy/docker-compose.yml` | `serving` | 8001 | yes | yes (sections 5, 12) |
| `deploy/docker-compose.yml` | `tarifguard` | 3000 | yes | yes (section 13); before that, the same container was probed on `127.0.0.1:13000` through a scratch overlay (sections 5, 12) |
| `deploy/docker-compose.yml` | `minio` (`objects`) | 9000, 9001 | yes | yes (section 11) |
| verification overlay | `db`, `ingestion`, `serving` | 55432, 18000, 18001 | yes | yes (sections 5, 8, 11) |

Host port 3000 was held by an unrelated process during the runs of sections 2 to 11, and during
the repeat in section 12 it was free but left alone. Section 13 then probed both consoles live on
their shipped `127.0.0.1:3000` while the port stayed free, so every published port of both files
has now been probed live.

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

The Postgres storage was tmpfs (no volume). Correction (recounted on 2026-11-30 from the same
JUnit files plus an offline JUnit run of each suite): the `postgres-parameterised cases run` figure
above counted every test whose name contains `postgres` and that was not skipped, which mixes in
offline tests and leaves out a skipped Postgres case. Counted as the cases that exist only with
`TARIFHUB_PG_TEST_URL` set plus those that skip without it:

| Suite | Tests (skipped) | Postgres cases collected | run | skipped |
|---|---|---|---|---|
| ingestion | 482 (2) | 142: 139 `[postgres]` legs and the 3 Postgres-only audit round-trip cases | 141 | 1 |
| serving | 151 (2) | 24 `[postgres]` legs | 24 | 0 |

One Postgres case was skipped: the Postgres leg of
`test_two_files_whose_names_differ_only_in_normalisation_are_refused`, together with its SQLite
leg, because it needs a file system that does not fold Unicode normalisation (Linux; macOS folds
it). Serving's two skips are the SQLite legs of two pgvector-only tests. No case failed.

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
   process. In this run the shipped `127.0.0.1:3000:3000` binding was verified statically
   (section 1) only; section 13 later probed it live.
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
6. The loopback-only result was measured on Docker Engine 29.9.3 only. Docker's documentation
   states that engines before 28.0.0 let hosts on the same network segment reach ports published
   to localhost
   ([publishing ports](https://docs.docker.com/engine/network/port-publishing/#publishing-ports)),
   so the isolation needs Engine 28.0.0 or later; older engines were not tested.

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

## 11. Follow-up: review fixes and the remaining live port probes

An independent review of the change led to these Compose fixes:

- the db healthcheck quotes its names and probes `127.0.0.1` over TCP, because the image's
  init-time server listens on its Unix socket only;
- under the e5 overlay the batch depends on a healthy db;
- the db container refuses a Postgres user, password or database outside `A-Z`, `a-z`, `0-9`,
  `_` (they go unescaped into the connection URLs), before Postgres starts;
- the root file's app and intelligence containers reach serving and TarifIQ inside the project
  (`http://serving:8000`, `http://intelligence:8070`) unless `TARIFHUB_COMPOSE_SERVING_URL` or
  `TARIFHUB_COMPOSE_TARIFIQ_URL` points them at a host-run service.

They were checked between 2026-11-29 23:58 and 2026-11-30 00:08 UTC with fresh throwaway passwords
and the same rules as above (own project names, an empty `--env-file`, nothing of other projects
touched, port 3000 never used). The blocks in this section are condensed from the raw logs further
than above: repeated lines are merged and `docker compose ps` columns reduced.

Rendered with `docker compose config`:

```text
## root file and deploy file: db healthcheck
  db healthcheck: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U \"$${POSTGRES_USER}\" -d \"$${POSTGRES_DB}\""]
## deploy + e5 (with or without the verification overlay), --profile batch
  ingestion-batch depends_on: {"db": "service_healthy"}
## deploy only, --profile batch (SQLite batch)
  ingestion-batch depends_on: {}
## root file, --profile services --profile apps
  intelligence, tarifguard, mcp, kassenflow, meldepilot: SERVING_BASE_URL "http://serving:8000"
  kassenflow, meldepilot: TARIFIQ_BASE_URL "http://intelligence:8070"
## root file, --profile apps with TARIFHUB_COMPOSE_SERVING_URL=http://host.docker.internal:8000
  tarifguard, mcp, kassenflow, meldepilot: SERVING_BASE_URL "http://host.docker.internal:8000"
## root file with a host SERVING_BASE_URL=http://localhost:8000 exported
  every client: SERVING_BASE_URL "http://serving:8000" (the host value does not reach them)
```

Name check and TCP healthcheck, live on the verification stack (deploy file) and the root file;
the invalid values are deliberate probe strings, not credentials:

```text
## valid values (default names, fresh hex password): verify overlay db
 Container tarifhub-verify-db Healthy
  stored healthcheck: ["CMD-SHELL","pg_isready -h 127.0.0.1 -U \"${POSTGRES_USER}\" -d \"${POSTGRES_DB}\""]
## invalid TARIFHUB_PG_USER (a hyphen), TARIFHUB_PG_PASSWORD (an at sign), TARIFHUB_PG_DB (a question mark): verify overlay db
  each: up exit=1: container tarifhub-verify-db exited (64)
  log: TARIFHUB_PG_USER, TARIFHUB_PG_PASSWORD and TARIFHUB_PG_DB may contain only A-Z, a-z, 0-9 and _ (they go unescaped into connection URLs)
## invalid TARIFHUB_PG_DB (a space) on the root file
  up exit=1: container tarifhub-db exited (64), same log line
```

The root file with the `services` and `apps` profiles, every service except `tarifguard`, on the
throwaway project `tarifhub-smoke75c` (images built for the run and removed by name afterwards). A
first attempt probed from inside `intelligence` before serving's uvicorn listened (serving has no
healthcheck in this file, so `up --wait` returns once it runs) and got a refused connection; the
run was repeated with a wait for `/health` before the in-container checks:

```text
$ docker compose -p tarifhub-smoke75c --env-file <empty> -f docker-compose.yml --profile services --profile apps up -d --no-build --wait db minio serving intelligence mcp kassenflow meldepilot
up exit=0 after 7 s
tarifhub-db             pgvector/pgvector:pg16           "/bin/sh -c 'for v i…"   Up 6 seconds (healthy)   127.0.0.1:5432->5432/tcp
tarifhub-intelligence   tarifhub-smoke75c-intelligence   "uvicorn tarifiq.mai…"   Up 6 seconds             127.0.0.1:8070->8070/tcp
tarifhub-kassenflow     tarifhub-smoke75c-kassenflow     "docker-entrypoint.s…"   Up 5 seconds             127.0.0.1:3001->3001/tcp
tarifhub-mcp            tarifhub-smoke75c-mcp            "tarifhub-mcp"           Up 5 seconds             127.0.0.1:8090->8090/tcp
tarifhub-meldepilot     tarifhub-smoke75c-meldepilot     "docker-entrypoint.s…"   Up 6 seconds             127.0.0.1:3002->3002/tcp
tarifhub-minio          minio/minio:latest               "/usr/bin/docker-ent…"   Up 6 seconds (healthy)   127.0.0.1:9000-9001->9000-9001/tcp
tarifhub-serving        tarifhub-smoke75c-serving        "uvicorn tarifhub_se…"   Up Less than a second    127.0.0.1:8000->8000/tcp

## each client's configured SERVING_BASE_URL (and TARIFIQ_BASE_URL), fetched from inside it
  tarifhub-intelligence SERVING_BASE_URL=http://serving:8000 -> HTTP 200 {"status":"ok"}
  tarifhub-mcp SERVING_BASE_URL=http://serving:8000 -> HTTP 200 {"status":"ok"}
  tarifhub-kassenflow SERVING_BASE_URL=http://serving:8000 -> {"status":"ok"}
  tarifhub-kassenflow TARIFIQ_BASE_URL=http://intelligence:8070 -> {"status":"ok","service":"tarifiq","version":"0.1.0"}
  tarifhub-meldepilot SERVING_BASE_URL=http://serving:8000 -> {"status":"ok"}
  tarifhub-meldepilot TARIFIQ_BASE_URL=http://intelligence:8070 -> {"status":"ok","service":"tarifiq","version":"0.1.0"}

## HTTP over 127.0.0.1
  :8000/health 200, :8070/health 200, :3001/ 200, :3002/ 200, :9000/minio/health/live 200, :9001/ 200
  :8090/mcp 406 (Accept header without text/event-stream; see below)
```

The MCP server's 406 comes from the `Accept` header: for a GET, the locked MCP SDK (`mcp` 1.30.0,
`mcp/server/streamable_http.py`) answers 406 ("Client must accept text/event-stream") when
`Accept` lacks `text/event-stream`, before it looks at any session header. The response shows that
the listener on 8090 answered, not that a session was rejected.

| Port | Listener | `127.0.0.1` | `<en0>` |
|---|---|---|---|
| 5432 | root `db` | connects | Connection refused |
| 9000, 9001 | root `minio` | connects | Connection refused |
| 8000 | root `serving` | connects | Connection refused |
| 8070 | root `intelligence` | connects | Connection refused |
| 8090 | root `mcp` | connects | Connection refused |
| 3001 | root `kassenflow` | connects | Connection refused |
| 3002 | root `meldepilot` | connects | Connection refused |
| 9000, 9001 | deploy `minio` (`objects` profile, project `tarifhub-smoke75d`) | connects | Connection refused |
| 55432 | verification overlay `db` | connects | Connection refused |
| 18000 | verification overlay `ingestion` | connects | Connection refused |
| 18001 | verification overlay `serving` | connects | Connection refused |

The verification overlay's `ingestion` and `serving` ran from the images already present
(`tarifhub-verify-ingestion` and `tarifhub-verify-serving`, built 2026-10-27, not rebuilt; the
probe tests the port binding, not the image contents) and answered `/health` with 200 on 18000 and
18001. Every container log held 0 occurrences of either password. Each project was removed with
`down -v --remove-orphans`; afterwards no container, volume or network of these projects remained,
no listener was left on their ports, and the unrelated containers on the machine kept running.

## 12. Sections 2 to 5 repeated on the final Compose files

Sections 2 to 4 ran with version A, before the name check and the TCP healthcheck changed how the
db starts and when its dependents may start. They were repeated with version C on 2026-11-30
between 00:18 and 00:24 UTC, with the setup of section 2: fresh throwaway passwords, the
non-default names `smoke75`, an empty `--env-file`, the e5 overlay, the throwaway project volume
`tarifhub-smoke75_tarifhub-pgdata`, and the same uncommitted scratch overlay (its own ingestion
image tag; the console published on `127.0.0.1:13000`). Host port 3000 was free during this run
(checked at 00:18, 00:19 and 00:23) but left alone, since the unrelated process that had held it
could return. The ingestion and console images came from the build cache of the first run; the
serving image was rebuilt, because its Dockerfile copies `services/serving/README.md`, which had
changed. Blocks are condensed as in section 11.

```text
$ docker compose "${S[@]}" config --volumes
tarifhub-pgdata
  top-level volume tarifhub-pgdata: name=tarifhub-smoke75_tarifhub-pgdata external=False
$ docker compose "${S[@]}" build ingestion serving tarifguard          # 00:19:09Z to 00:22:11Z
$ docker compose "${S[@]}" up -d --no-build --wait
 Container tarifhub-db Healthy
 Container tarifhub-ingestion Starting
 Container tarifhub-serving Starting
 Container tarifhub-ingestion Healthy
 Container tarifhub-serving Healthy
 Container tarifhub-tarifguard Starting
 Container tarifhub-tarifguard Healthy
up exit=0 after 19 s
$ docker compose "${S[@]}" ps
NAME                  IMAGE                         COMMAND                  STATUS                    PORTS
tarifhub-db           pgvector/pgvector:pg16        "/bin/sh -c 'for v i…"   Up 17 seconds (healthy)   127.0.0.1:5432->5432/tcp
tarifhub-ingestion    tarifhub-smoke75-ingestion    "uvicorn tarifhub_in…"   Up 11 seconds (healthy)   127.0.0.1:8000->8000/tcp
tarifhub-serving      tarifhub-smoke75-serving      "uvicorn tarifhub_se…"   Up 11 seconds (healthy)   127.0.0.1:8001->8000/tcp
tarifhub-tarifguard   tarifhub-smoke75-tarifguard   "docker-entrypoint.s…"   Up 5 seconds (healthy)    127.0.0.1:13000->3000/tcp
# db healthcheck as stored on the container, and its last probe:
["CMD-SHELL","pg_isready -h 127.0.0.1 -U \"${POSTGRES_USER}\" -d \"${POSTGRES_DB}\""]
0 127.0.0.1:5432 - accepting connections
```

The db started through the name check (its command is the `sh` wrapper) and became healthy through
the TCP probe, which now reports `127.0.0.1:5432` where the first run's socket probe reported
`/var/run/postgresql:5432`; ingestion and serving started only after that, the console after
them.

```text
$ curl -s http://127.0.0.1:8000/health
{"status":"ok","service":"tarifhub-ingest","version":"0.1.0"}  -> HTTP 200
$ curl -s http://127.0.0.1:8001/health
{"status":"ok"}  -> HTTP 200
$ curl -s http://127.0.0.1:13000/
HTTP 200, 14961 bytes
<title>TarifGuard Console</title>
```

The flagged fixture was seeded exactly as in section 3: the same `EAL/0010.00` record, frozen by
the package's `freeze()` and stored through `TariffRepository.add`, from the host over
`127.0.0.1:5432` with the URL composed from the same variables. `POST /ingest/sample` still
answered 404 (finding 2 in section 9), and `ANTHROPIC_API_KEY` was unset in the ingestion
container.

```text
{"stored": true, "tariff_system": "EAL", "tariff_code": "0010.00", "version": 1, "requires_review": true, "harmonization_confidence": 0.71, "record_hash": "230a78f5b917582f97d32434d9d7cb496d91149c2ffa96867df838a7d9544929"}
$ curl -s 'http://127.0.0.1:13000/api/tariffs?limit=50'
HTTP 200
1 records: EAL/0010.00 v1
$ curl -s http://127.0.0.1:13000/api/review          # the queue, proxied to ingestion GET /review/queue
HTTP 200
1 queue item(s)
  {"tariff_system": "EAL", "tariff_code": "0010.00", "version": 1, "record_hash": "230a78f5b917582f97d32434d9d7cb496d91149c2ffa96867df838a7d9544929", "confidence": 0.71, "flagged_reason": "harmonization_confidence 0.71 < 0.85"}
$ curl -s -X POST http://127.0.0.1:13000/api/review -H 'content-type: application/json' -d '<the approve body of section 4>'
HTTP 200
{"ok": true, "tariff_system": "EAL", "tariff_code": "0010.00", "action": "approve", "frozen": true, "version": 2, "record_hash": "39eb2d61956b764e7b6fd05c2775886bdd6e9dfb48e272ba773649ed32bad702", "message": "Approved the proposal verbatim and froze v2."}
$ curl -s http://127.0.0.1:8000/tariffs/0010.00                     # ingestion, AFTER
{"tariff_system": "EAL", "tariff_code": "0010.00", "version": 2, "requires_review": false, "harmonization_confidence": 1.0, "record_hash": "39eb2d61956b764e7b6fd05c2775886bdd6e9dfb48e272ba773649ed32bad702"}
$ curl -s http://127.0.0.1:13000/api/review                       # console queue, AFTER
0 queue item(s)
$ curl -s http://127.0.0.1:8001/api/v1/tariffs/EAL/0010.00          # serving, AFTER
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

The hashes equal those of section 4: the same fixture and the same decision freeze to the same
content. Version 1 stayed stored unchanged.

| Port | Listener | `127.0.0.1` | `<en0>` |
|---|---|---|---|
| 5432 | deploy `db` | connects | Connection refused |
| 8000 | deploy `ingestion` review API | connects | Connection refused |
| 8001 | deploy `serving` | connects | Connection refused |
| 13000 | deploy `tarifguard` (3000 in the shipped file) | connects | Connection refused |

Over HTTP, `127.0.0.1` answered 200 on 8000, 8001 and 13000, while `<en0>` gave
`curl: (7) ... Couldn't connect to server`; `[::1]` is not published (`curl: (7)` on 8000 and
8001). The four container logs held 0 occurrences of either password and ingestion and serving 0
HTTP 5xx lines. `down -v --remove-orphans` removed the four containers, the network and the volume;
afterwards no container, volume or network of the project remained, the three images built for the
run were removed by name, and the unrelated containers on the machine kept running.

## 13. Both consoles on the shipped port 3000

Host port 3000 stayed free after section 12, so on 2026-11-30 between 00:31 and 00:33 UTC both
consoles were probed live on their shipped binding `127.0.0.1:3000`. Each stack was started only
after a last check, immediately before `up`, that nothing listened on 3000 (otherwise the run
would have been skipped), and torn down straight after its probes. Fresh throwaway passwords, an
empty `--env-file` and throwaway projects as before; the deploy stack used the e5 overlay and a
scratch overlay that sets only the ingestion image tag (no port override); the root stack used the
`services` and `apps` profiles with only `db`, `serving` and `tarifguard` started. While a stack
ran, the only listener on 3000 was Docker Desktop's port proxy on `127.0.0.1:3000`; after each
teardown nothing listened there. Blocks are condensed as in section 11.

```text
## deploy file (project tarifhub-smoke75), port 3000 free at 00:31:30
$ docker compose -p tarifhub-smoke75 --env-file <empty> -f deploy/docker-compose.yml -f deploy/docker-compose.e5.yml -f <tag-only scratch overlay> --profile app up -d --no-build --wait
up exit=0 after 17 s
tarifhub-db Up 17 seconds (healthy) 127.0.0.1:5432->5432/tcp
tarifhub-ingestion Up 11 seconds (healthy) 127.0.0.1:8000->8000/tcp
tarifhub-serving Up 11 seconds (healthy) 127.0.0.1:8001->8000/tcp
tarifhub-tarifguard Up 5 seconds (healthy) 127.0.0.1:3000->3000/tcp
$ curl -s http://127.0.0.1:3000/
  HTTP 200, 14961 bytes
  <title>TarifGuard Console</title>
$ curl -s 'http://127.0.0.1:3000/api/tariffs?limit=5'   -> HTTP 200

## root file (project tarifhub-smoke75c), port 3000 free at 00:31:59
$ docker compose -p tarifhub-smoke75c --env-file <empty> -f docker-compose.yml --profile services --profile apps up -d --no-build --wait db serving tarifguard
up exit=0 after 7 s
tarifhub-db Up 7 seconds (healthy) 127.0.0.1:5432->5432/tcp
tarifhub-serving Up 1 second 127.0.0.1:8000->8000/tcp
tarifhub-tarifguard Up 7 seconds 127.0.0.1:3000->3000/tcp
  console SERVING_BASE_URL inside the container: http://serving:8000
$ curl -s http://127.0.0.1:3000/
  HTTP 200, 14961 bytes
  <title>TarifGuard Console</title>
$ curl -s 'http://127.0.0.1:3000/api/tariffs?limit=5'   (proxied to http://serving:8000; schema-empty db)
[]  -> HTTP 200
```

| Port | Listener | `127.0.0.1` | `<en0>` |
|---|---|---|---|
| 3000 | deploy `tarifguard`, shipped binding | connects | Connection refused |
| 3000 | root `tarifguard`, shipped binding | connects | Connection refused |

In both runs `<en0>:3000` gave `curl: (7) ... Couldn't connect to server` over HTTP, and `[::1]:3000`
did the same. The container logs held 0 occurrences of either password. Each project was removed
with `down -v --remove-orphans`; no container, volume or network of either project remained, the
five images built for these probes were removed by name, and the unrelated containers on the
machine kept running. The root console reached serving inside the project, its default; running
the root `apps` profile alone against a host-run serving needs the override described in arc42 §7.
