#!/bin/zsh
# Starts one Analyst API process for the live runs: its own copy of the store (comparison
# c0df10eba550), its own runs and books folders, the route by TARIFHUB_ANALYST_PROVIDER.
# usage: start-api.sh <claude|local> <port> <limit usd for claude>
# For the Claude route the key is read from TARIFHUB_ANTHROPIC_KEY into a shell variable and given
# to this one process as ANTHROPIC_API_KEY; it is never exported, echoed or written.
# Run from the repository root.
set -u
ROUTE=$1; PORT=$2; LIMIT=${3:-0}
S=${LIVE_DIR:?set LIVE_DIR: a folder whose inst/ holds store.db and al.db of the prepared comparison}
VENV=${VENV:?set VENV: the venv of tools/commentary_rag}
L=$S/live/$ROUTE
mkdir -p $L/inst $L/runs $L/books
[[ -f $L/inst/store.db ]] || cp $S/inst/store.db $S/inst/al.db $L/inst/
unset GEMINI_API_KEY ANTHROPIC_API_KEY TARIFHUB_ANALYST_VERIFIER TARIFHUB_ANALYST_SECOND_CHECK
export HF_HUB_OFFLINE=1 OTEL_EXPORTER_OTLP_ENDPOINT=
export TARIFHUB_ANALYST_STORE_URL="sqlite:///$L/inst/store.db" TARIFHUB_DB_URL="sqlite:///$L/inst/al.db"
export TARIFHUB_ANALYST_RUNS=$L/runs TARIFHUB_ANALYST_BOOKS=$L/books TARIFHUB_ANALYST_CACHE=$L/cache
export TARIFHUB_ANALYST_PROVIDER=$ROUTE
if [[ $ROUTE == claude ]]; then
  K=$TARIFHUB_ANTHROPIC_KEY
  unset TARIFHUB_ANTHROPIC_KEY
  [[ -n $K ]] || { echo "no key in TARIFHUB_ANTHROPIC_KEY: stop"; exit 2; }
  echo "route claude, key: loaded (not shown), limit USD $LIMIT"
  ANTHROPIC_API_KEY=$K TARIFHUB_ANALYST_LIMIT_USD=$LIMIT exec $VENV/bin/uvicorn analyst_api:app \
    --app-dir tools/commentary_rag --host 127.0.0.1 --port $PORT
else
  unset TARIFHUB_ANTHROPIC_KEY
  echo "route local, no Anthropic key"
  exec $VENV/bin/uvicorn analyst_api:app --app-dir tools/commentary_rag --host 127.0.0.1 --port $PORT
fi
