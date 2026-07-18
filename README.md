# AgentFlight

AgentFlight records an agent journey as an append-only stream of observable events. It is
designed to explain how user intent became tool calls and outcomes without treating hidden
model reasoning as an audit record.

The current vertical slice includes:

- versioned journey and event contracts;
- a FastAPI ingestion and query API;
- server-assigned, monotonic event sequencing;
- a synchronous Python SDK with context-manager lifecycle;
- an OpenAI Agents SDK adapter using real runtime lifecycle hooks;
- redaction before events leave the SDK process;
- SQLite for zero-configuration development and PostgreSQL support for deployment.

## Run locally

```bash
./scripts/demo.sh
```

The demo command installs missing dependencies, starts the API, records both real Agents SDK tool
description variants, and starts the React timeline at `http://127.0.0.1:5173`. OpenAPI
documentation is available at `http://127.0.0.1:8000/docs`. Press Ctrl-C to stop both services.

The runner uses the standard `npm` distributed with Node.js; a global `pnpm` installation is not
required. To check service startup without making OpenAI API calls, run:

```bash
AGENTFLIGHT_SKIP_AGENT_DEMO=1 AGENTFLIGHT_DEMO_ONCE=1 ./scripts/demo.sh
```

Run the tests with:

```bash
uv run pytest
```

## Run the real framework demo

Start the API, then load the ignored local environment and run the example:

```bash
set -a; source .env.local; set +a
uv run python examples/openai_agents_crime_demo.py --variant specific
```

This uses a real OpenAI Agents SDK `Agent`, `Runner`, and function tool. AgentFlight records model,
agent, tool-discovery, tool-invocation, usage, and final-response events through runtime hooks.

## Minimal instrumentation

```python
from agentflight.sdk import Recorder

recorder = Recorder("http://127.0.0.1:8000", app_name="demo")

with recorder.journey(
    user_prompt="Show me recent crime trends around Chester",
    intended_outcome="Find recent crime trends in Chester",
) as journey:
    journey.record("model.requested", {"model": "example-model"})
    journey.record(
        "tool.invocation.completed",
        {"tool_name": "area_crime_summary", "arguments": {"location": "Chester"}},
    )
```

## Configuration

- `AGENTFLIGHT_DATABASE_URL`: SQLAlchemy database URL. Defaults to `sqlite:///./agentflight.db`.
- `AGENTFLIGHT_API_KEY`: optional API key required in the `X-AgentFlight-Key` header.

See [docs/architecture.md](docs/architecture.md) for boundaries and design decisions.
