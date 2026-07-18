from __future__ import annotations

from types import TracebackType
from typing import Any, Literal, Protocol, Self
from uuid import UUID

import httpx

from agentflight.models import EventCreate, JourneyComplete, JourneyCreate, JourneyRead
from agentflight.redaction import Redactor


class HttpClient(Protocol):
    def post(self, url: str, **kwargs: Any) -> httpx.Response: ...


class Recorder:
    def __init__(
        self,
        base_url: str,
        *,
        app_name: str,
        environment: str = "development",
        api_key: str | None = None,
        timeout: float = 10.0,
        redactor: Redactor | None = None,
        client: HttpClient | None = None,
    ) -> None:
        headers = {"X-AgentFlight-Key": api_key} if api_key else {}
        self.app_name = app_name
        self.environment = environment
        self.redactor = redactor or Redactor()
        self.client = client or httpx.Client(base_url=base_url, headers=headers, timeout=timeout)

    def journey(
        self,
        *,
        user_prompt: str,
        intended_outcome: str | None = None,
        model_provider: str | None = None,
        model_name: str | None = None,
        trace_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Journey:
        data = JourneyCreate(
            app_name=self.app_name,
            environment=self.environment,
            user_prompt=self.redactor.redact(user_prompt),
            intended_outcome=self.redactor.redact(intended_outcome),
            model_provider=model_provider,
            model_name=model_name,
            trace_id=trace_id,
            metadata=self.redactor.redact(metadata or {}),
        )
        response = self.client.post("/v1/journeys", json=data.model_dump(mode="json"))
        response.raise_for_status()
        created = JourneyRead.model_validate(response.json())
        return Journey(self, created.journey_id)


class Journey:
    def __init__(self, recorder: Recorder, journey_id: UUID) -> None:
        self.recorder = recorder
        self.journey_id = journey_id
        self.closed = False

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        if exc_value is None:
            self.complete()
        else:
            self.complete(status="failed", metadata={"error_type": type(exc_value).__name__})
        return False

    def record(
        self,
        event_type: str,
        payload: dict[str, Any] | None = None,
        *,
        source: str = "sdk",
        trace_id: str | None = None,
        span_id: str | None = None,
        parent_event_id: UUID | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> UUID:
        if self.closed:
            raise RuntimeError("cannot record an event after the journey has completed")
        event = EventCreate(
            event_type=event_type,
            source=source,
            trace_id=trace_id,
            span_id=span_id,
            parent_event_id=parent_event_id,
            payload=self.recorder.redactor.redact(payload or {}),
            metadata=self.recorder.redactor.redact(metadata or {}),
        )
        response = self.recorder.client.post(
            f"/v1/journeys/{self.journey_id}/events",
            json={"events": [event.model_dump(mode="json")]},
        )
        response.raise_for_status()
        return event.event_id

    def complete(
        self,
        *,
        status: str = "completed",
        outcome_status: str = "unknown",
        final_response: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> JourneyRead:
        if self.closed:
            raise RuntimeError("journey has already completed")
        data = JourneyComplete(
            status=status,  # type: ignore[arg-type]
            outcome_status=outcome_status,  # type: ignore[arg-type]
            final_response=self.recorder.redactor.redact(final_response),
            metadata=self.recorder.redactor.redact(metadata or {}),
        )
        response = self.recorder.client.post(
            f"/v1/journeys/{self.journey_id}/complete", json=data.model_dump(mode="json")
        )
        response.raise_for_status()
        self.closed = True
        return JourneyRead.model_validate(response.json())
