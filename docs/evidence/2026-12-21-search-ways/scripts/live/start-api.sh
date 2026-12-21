#!/bin/zsh
# Start from the repository root. Keep each route's store, persistent budget and timing log separate.
set -eu
set +x
route=$1
key=""
if [[ "$route" == claude ]]; then
  key=${TARIFHUB_ANTHROPIC_KEY:?Claude key missing}
  port=8094
elif [[ "$route" == local ]]; then
  port=8095
else
  exit 2
fi
unset TARIFHUB_ANTHROPIC_KEY ANTHROPIC_API_KEY OPENAI_API_KEY GEMINI_API_KEY
unset TARIFHUB_ANALYST_VERIFIER TARIFHUB_ANALYST_SECOND_CHECK TARIFHUB_EVIDENCE_APPROVALS TARIFHUB_ANALYST_MANIFEST
unset TARIFHUB_ANALYST_AGENT_MODEL TARIFHUB_ANALYST_LOCAL_MODEL TARIFHUB_ANALYST_OLLAMA TARIFHUB_ANALYST_NUM_CTX
unset TARIFHUB_ANALYST_SCHEMA_HINT TARIFHUB_ANALYST_THINK TARIFHUB_ANALYST_SEED TARIFHUB_ANALYST_TEMPERATURE TARIFHUB_ANALYST_MAX_OUTPUT
dir=$PWD/.scratch/live/$route
mkdir -p "$dir"/{inst,runs,books,cache}
for db in store.db al.db; do
  [[ -f "$dir/inst/$db" ]] || cp ".scratch/inst/$db" "$dir/inst/"
  cmp ".scratch/inst/$db" "$dir/inst/$db"
done
export HF_HUB_OFFLINE=1 OTEL_EXPORTER_OTLP_ENDPOINT= PYTHONPATH="$PWD/tools/commentary_rag"
export TARIFHUB_ANALYST_STORE_URL="sqlite:///$dir/inst/store.db" TARIFHUB_DB_URL="sqlite:///$dir/inst/al.db"
export TARIFHUB_ANALYST_RUNS=$dir/runs TARIFHUB_ANALYST_BOOKS=$dir/books TARIFHUB_ANALYST_CACHE=$dir/cache
export TARIFHUB_ANALYST_PROVIDER=$route SEARCH_TIMINGS=$dir/times.jsonl
args=(timed_api:app --app-dir "${0:A:h}" --host 127.0.0.1 --port "$port" --no-access-log)
if [[ "$route" == claude ]]; then
  ANTHROPIC_API_KEY=$key TARIFHUB_ANALYST_LIMIT_USD=25 exec "$VENV/bin/uvicorn" "${args[@]}"
else
  exec "$VENV/bin/uvicorn" "${args[@]}"
fi
