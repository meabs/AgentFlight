from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from contextlib import suppress
from typing import Any

from agents import Agent, RunConfig, RunHooks, Runner
from agents.items import ModelResponse
from agents.result import RunResult
from agents.run_context import AgentHookContext, RunContextWrapper
from agents.tool import Tool

from agentflight.models import ToolRisk
from agentflight.sdk import Journey, Recorder


def _sha256(value: str) -> str:
    return f"sha256:{hashlib.sha256(value.encode()).hexdigest()}"


def _json_value(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    return str(value)


def _tool_payload(tool: Tool, risk: ToolRisk) -> dict[str, Any]:
    name = getattr(tool, "name", type(tool).__name__)
    description = getattr(tool, "description", None)
    schema = getattr(tool, "params_json_schema", None)
    return {
        "tool_name": name,
        "tool_type": type(tool).__name__,
        "description_hash": _sha256(description or ""),
        "schema_hash": _sha256(json.dumps(schema or {}, sort_keys=True)),
        "risk": risk,
    }


class AgentFlightHooks(RunHooks[Any]):
    """Translate OpenAI Agents SDK lifecycle hooks into AgentFlight events."""

    def __init__(
        self,
        journey: Journey,
        *,
        tool_risks: Mapping[str, ToolRisk] | None = None,
    ) -> None:
        self.journey = journey
        self.tool_risks = dict(tool_risks or {})
        self._tool_parent_events: dict[str, Any] = {}

    def risk_for(self, tool: Tool) -> ToolRisk:
        return self.tool_risks.get(getattr(tool, "name", ""), "read_only")

    async def on_agent_start(self, context: AgentHookContext[Any], agent: Agent[Any]) -> None:
        self.journey.record("agent.started", {"agent_name": agent.name}, source="openai-agents")

    async def on_agent_end(
        self, context: AgentHookContext[Any], agent: Agent[Any], output: Any
    ) -> None:
        self.journey.record(
            "agent.completed",
            {"agent_name": agent.name, "output": _json_value(output)},
            source="openai-agents",
        )

    async def on_llm_start(
        self,
        context: RunContextWrapper[Any],
        agent: Agent[Any],
        system_prompt: str | None,
        input_items: list[Any],
    ) -> None:
        model_name = agent.model if isinstance(agent.model, str) else type(agent.model).__name__
        self.journey.record(
            "model.requested",
            {
                "agent_name": agent.name,
                "model": model_name,
                "system_prompt_hash": _sha256(system_prompt or ""),
                "input_item_count": len(input_items),
            },
            source="openai-agents",
        )

    async def on_llm_end(
        self,
        context: RunContextWrapper[Any],
        agent: Agent[Any],
        response: ModelResponse,
    ) -> None:
        usage = response.usage
        self.journey.record(
            "model.responded",
            {
                "agent_name": agent.name,
                "response_id": response.response_id,
                "request_id": response.request_id,
                "output_item_count": len(response.output),
                "usage": {
                    "requests": usage.requests,
                    "input_tokens": usage.input_tokens,
                    "output_tokens": usage.output_tokens,
                    "total_tokens": usage.total_tokens,
                },
            },
            source="openai-agents",
        )

    async def on_tool_start(
        self, context: RunContextWrapper[Any], agent: Agent[Any], tool: Tool
    ) -> None:
        call_id = str(getattr(context, "tool_call_id", ""))
        arguments = getattr(context, "tool_arguments", None)
        if isinstance(arguments, str):
            with suppress(json.JSONDecodeError):
                arguments = json.loads(arguments)
        event_id = self.journey.record(
            "tool.invocation.requested",
            {
                **_tool_payload(tool, self.risk_for(tool)),
                "tool_call_id": call_id or None,
                "arguments": _json_value(arguments),
                "agent_name": agent.name,
            },
            source="openai-agents",
        )
        if call_id:
            self._tool_parent_events[call_id] = event_id

    async def on_tool_end(
        self,
        context: RunContextWrapper[Any],
        agent: Agent[Any],
        tool: Tool,
        result: object,
    ) -> None:
        call_id = str(getattr(context, "tool_call_id", ""))
        self.journey.record(
            "tool.invocation.completed",
            {
                **_tool_payload(tool, self.risk_for(tool)),
                "tool_call_id": call_id or None,
                "result": _json_value(result),
                "agent_name": agent.name,
            },
            source="openai-agents",
            parent_event_id=self._tool_parent_events.get(call_id),
        )

    async def on_handoff(
        self,
        context: RunContextWrapper[Any],
        from_agent: Agent[Any],
        to_agent: Agent[Any],
    ) -> None:
        self.journey.record(
            "agent.handoff",
            {"from_agent": from_agent.name, "to_agent": to_agent.name},
            source="openai-agents",
        )


async def run_recorded(
    recorder: Recorder,
    agent: Agent[Any],
    user_prompt: str,
    *,
    intended_outcome: str | None = None,
    tool_risks: Mapping[str, ToolRisk] | None = None,
    run_config: RunConfig | None = None,
) -> RunResult:
    """Run a real Agents SDK agent and record its observable lifecycle."""
    with recorder.journey(
        user_prompt=user_prompt,
        intended_outcome=intended_outcome,
        model_provider="openai",
        model_name=agent.model if isinstance(agent.model, str) else None,
        metadata={"framework": "openai-agents"},
    ) as journey:
        risks = dict(tool_risks or {})
        for tool in agent.tools:
            journey.record(
                "tool.discovered",
                _tool_payload(tool, risks.get(getattr(tool, "name", ""), "read_only")),
                source="openai-agents",
            )
        hooks = AgentFlightHooks(journey, tool_risks=risks)
        result = await Runner.run(agent, user_prompt, hooks=hooks, run_config=run_config)
        journey.record(
            "model.final_response",
            {"output": _json_value(result.final_output), "last_agent": result.last_agent.name},
            source="openai-agents",
        )
        return result
