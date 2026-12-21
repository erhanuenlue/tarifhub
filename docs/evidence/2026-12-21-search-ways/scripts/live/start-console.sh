#!/bin/zsh
# Use the same production build for both servers. Next reads the API base URL at request time.
set -eu
unset TARIFHUB_ANTHROPIC_KEY ANTHROPIC_API_KEY OPENAI_API_KEY GEMINI_API_KEY
case $1 in
  local) api=8095; port=3095 ;;
  claude) api=8094; port=3094 ;;
  *) exit 2 ;;
esac
cd apps/tarifguard
[[ -d .next/standalone/.next/static ]] || cp -R .next/static .next/standalone/.next/
[[ -d .next/standalone/public ]] || cp -R public .next/standalone/
export HOSTNAME=127.0.0.1 PORT=$port ANALYST_BASE_URL=http://127.0.0.1:$api NEXT_TELEMETRY_DISABLED=1
exec node .next/standalone/server.js
