from __future__ import annotations

import argparse
import asyncio
import os

from agents import Agent, function_tool

from agentflight.integrations.openai_agents import run_recorded
from agentflight.sdk import Recorder

AREA_DATA = {
    "chester": "Recorded crime fell 8% over the last three months; bicycle theft rose 3%.",
    "liverpool": "Recorded crime was broadly flat; shoplifting rose 6% over three months.",
}


def crime_summary_tool(description: str):  # type: ignore[no-untyped-def]
    @function_tool(
        name_override="area_crime_summary",
        description_override=description,
    )
    def area_crime_summary(location: str, months: int = 3) -> str:
        """Return a crime summary for a location."""
        summary = AREA_DATA.get(
            location.lower(), "No crime summary is available for that location."
        )
        return f"Period: {months} months. {summary}"

    return area_crime_summary


def build_agent(variant: str, model: str) -> Agent:
    descriptions = {
        "vague": "Retrieve available area information.",
        "specific": (
            "Find recent recorded-crime levels and trends for a named UK location. "
            "Use when the user asks about crime, safety statistics, or changes over time."
        ),
    }
    tool = crime_summary_tool(descriptions[variant])
    return Agent(
        name="Area report assistant",
        instructions=(
            "Answer questions about UK areas using the available tools. "
            "Do not invent local statistics. Be concise and mention the period covered."
        ),
        model=model,
        tools=[tool],
    )


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("prompt", nargs="?", default="Show me recent crime trends around Chester")
    parser.add_argument("--variant", choices=["vague", "specific"], default="specific")
    parser.add_argument("--model", default=os.getenv("AGENTFLIGHT_MODEL", "gpt-5-mini"))
    parser.add_argument("--api-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()

    recorder = Recorder(args.api_url, app_name="openai-agents-crime-demo")
    result = await run_recorded(
        recorder,
        build_agent(args.variant, args.model),
        args.prompt,
        intended_outcome="Provide recent crime trends for the requested location",
    )
    print(result.final_output)


if __name__ == "__main__":
    asyncio.run(main())
