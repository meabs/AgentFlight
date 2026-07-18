#!/usr/bin/env bash
set -euo pipefail

repo_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_dir"

cleanup() {
  if [[ -n "${api_pid:-}" ]]; then kill "$api_pid" 2>/dev/null || true; fi
  if [[ -n "${web_pid:-}" ]]; then kill "$web_pid" 2>/dev/null || true; fi
}
trap cleanup EXIT INT TERM

if [[ ! -d .venv ]]; then uv sync --extra dev; fi
if [[ ! -d apps/web/node_modules ]]; then npm --prefix apps/web install; fi

uv run uvicorn agentflight.api:app --host 127.0.0.1 --port 8000 > /tmp/agentflight-api.log 2>&1 &
api_pid=$!

for _ in {1..40}; do
  if curl -fs http://127.0.0.1:8000/health >/dev/null 2>&1; then break; fi
  sleep 0.25
done
curl -fsS http://127.0.0.1:8000/health >/dev/null

if [[ -f .env.local ]]; then
  set -a
  source ./.env.local
  set +a
fi

if [[ "${AGENTFLIGHT_SKIP_AGENT_DEMO:-0}" == "1" ]]; then
  echo "Skipping live agent journeys for startup smoke test."
elif [[ -n "${OPENAI_API_KEY:-}" ]]; then
  uv run python examples/openai_agents_crime_demo.py --variant vague >/dev/null
  uv run python examples/openai_agents_crime_demo.py --variant specific >/dev/null
else
  echo "OPENAI_API_KEY is absent; starting the UI without creating a live agent journey."
fi

npm --prefix apps/web run dev > /tmp/agentflight-web.log 2>&1 &
web_pid=$!
for _ in {1..40}; do
  if curl -fs http://127.0.0.1:5173 >/dev/null 2>&1; then break; fi
  sleep 0.25
done
curl -fsS http://127.0.0.1:5173 >/dev/null

if [[ "${AGENTFLIGHT_DEMO_ONCE:-0}" == "1" ]]; then
  echo "AgentFlight demo smoke test passed."
  exit 0
fi

echo ""
echo "AgentFlight is ready"
echo "  Timeline: http://127.0.0.1:5173"
echo "  API docs: http://127.0.0.1:8000/docs"
echo "  Logs:     /tmp/agentflight-api.log and /tmp/agentflight-web.log"
echo ""
echo "Press Ctrl-C to stop both services."
wait "$web_pid"
