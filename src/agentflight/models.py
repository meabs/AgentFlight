from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator

JourneyStatus = Literal["running", "completed", "failed", "cancelled"]
OutcomeStatus = Literal["unknown", "passed", "failed", "partial"]
ToolRisk = Literal["read_only", "reversible", "irreversible", "sensitive"]


def utc_now() -> datetime:
    return datetime.now(UTC)


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class JourneyCreate(Contract):
    app_name: str = Field(min_length=1, max_length=200)
    environment: str = Field(default="development", min_length=1, max_length=100)
    user_prompt: str = Field(min_length=1)
    intended_outcome: str | None = None
    model_provider: str | None = None
    model_name: str | None = None
    trace_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class JourneyComplete(Contract):
    status: Literal["completed", "failed", "cancelled"] = "completed"
    outcome_status: OutcomeStatus = "unknown"
    final_response: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class JourneyRead(Contract):
    journey_id: UUID
    app_name: str
    environment: str
    status: JourneyStatus
    user_prompt: str
    intended_outcome: str | None
    started_at: datetime
    completed_at: datetime | None
    model_provider: str | None
    model_name: str | None
    trace_id: str | None
    total_tokens: int
    total_cost: float | None
    outcome_status: OutcomeStatus
    event_count: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)


class EventCreate(Contract):
    event_id: UUID = Field(default_factory=uuid4)
    event_type: str = Field(min_length=3, max_length=200)
    occurred_at: datetime = Field(default_factory=utc_now)
    source: str = Field(default="sdk", min_length=1, max_length=200)
    trace_id: str | None = None
    span_id: str | None = None
    parent_event_id: UUID | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    schema_version: int = Field(default=1, ge=1)

    @field_validator("event_type")
    @classmethod
    def validate_event_type(cls, value: str) -> str:
        parts = value.split(".")
        if len(parts) < 2 or any(not part.replace("_", "").isalnum() for part in parts):
            raise ValueError("event_type must be a dotted name such as 'tool.invocation.completed'")
        return value


class EventBatchCreate(Contract):
    events: list[EventCreate] = Field(min_length=1, max_length=500)


class JourneyEvent(EventCreate):
    journey_id: UUID
    sequence: int = Field(ge=1)
    ingested_at: datetime


class JourneyDetail(Contract):
    journey: JourneyRead
    events: list[JourneyEvent]
