from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Select, desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agentflight.models import (
    EventCreate,
    JourneyComplete,
    JourneyCreate,
    JourneyEvent,
    JourneyRead,
    utc_now,
)
from agentflight.tables import EventRow, JourneyRow


class JourneyNotFoundError(Exception):
    pass


class DuplicateEventError(Exception):
    pass


def _journey_read(row: JourneyRow) -> JourneyRead:
    return JourneyRead(
        journey_id=UUID(row.journey_id),
        app_name=row.app_name,
        environment=row.environment,
        status=row.status,  # type: ignore[arg-type]
        user_prompt=row.user_prompt,
        intended_outcome=row.intended_outcome,
        started_at=row.started_at,
        completed_at=row.completed_at,
        model_provider=row.model_provider,
        model_name=row.model_name,
        trace_id=row.trace_id,
        total_tokens=row.total_tokens,
        total_cost=row.total_cost,
        outcome_status=row.outcome_status,  # type: ignore[arg-type]
        event_count=row.event_count,
        metadata=row.metadata_json,
    )


def _event_read(row: EventRow) -> JourneyEvent:
    return JourneyEvent(
        event_id=UUID(row.event_id),
        journey_id=UUID(row.journey_id),
        sequence=row.sequence,
        event_type=row.event_type,
        occurred_at=row.occurred_at,
        ingested_at=row.ingested_at,
        source=row.source,
        trace_id=row.trace_id,
        span_id=row.span_id,
        parent_event_id=UUID(row.parent_event_id) if row.parent_event_id else None,
        payload=row.payload,
        metadata=row.metadata_json,
        schema_version=row.schema_version,
    )


def create_journey(session: Session, data: JourneyCreate) -> JourneyRead:
    now = utc_now()
    row = JourneyRow(
        journey_id=str(uuid4()),
        app_name=data.app_name,
        environment=data.environment,
        status="running",
        user_prompt=data.user_prompt,
        intended_outcome=data.intended_outcome,
        started_at=now,
        completed_at=None,
        model_provider=data.model_provider,
        model_name=data.model_name,
        trace_id=data.trace_id,
        total_tokens=0,
        total_cost=None,
        outcome_status="unknown",
        event_count=0,
        metadata_json=data.metadata,
    )
    session.add(row)
    session.flush()
    append_events(
        session,
        UUID(row.journey_id),
        [
            EventCreate(
                event_type="journey.started", source="api", payload=data.model_dump(mode="json")
            )
        ],
    )
    session.commit()
    session.refresh(row)
    return _journey_read(row)


def get_journey_row(session: Session, journey_id: UUID) -> JourneyRow:
    row = session.get(JourneyRow, str(journey_id))
    if row is None:
        raise JourneyNotFoundError(str(journey_id))
    return row


def get_journey(session: Session, journey_id: UUID) -> JourneyRead:
    return _journey_read(get_journey_row(session, journey_id))


def list_journeys(
    session: Session, *, app_name: str | None = None, limit: int = 50, offset: int = 0
) -> list[JourneyRead]:
    statement: Select[tuple[JourneyRow]] = select(JourneyRow)
    if app_name:
        statement = statement.where(JourneyRow.app_name == app_name)
    rows = session.scalars(
        statement.order_by(desc(JourneyRow.started_at)).limit(limit).offset(offset)
    ).all()
    return [_journey_read(row) for row in rows]


def append_events(
    session: Session, journey_id: UUID, events: list[EventCreate]
) -> list[JourneyEvent]:
    journey = get_journey_row(session, journey_id)
    start = journey.event_count
    now = utc_now()
    rows = [
        EventRow(
            event_id=str(event.event_id),
            journey_id=str(journey_id),
            sequence=start + index,
            event_type=event.event_type,
            occurred_at=event.occurred_at,
            ingested_at=now,
            source=event.source,
            trace_id=event.trace_id,
            span_id=event.span_id,
            parent_event_id=str(event.parent_event_id) if event.parent_event_id else None,
            payload=event.payload,
            metadata_json=event.metadata,
            schema_version=event.schema_version,
        )
        for index, event in enumerate(events, start=1)
    ]
    session.add_all(rows)
    journey.event_count += len(rows)
    try:
        session.flush()
    except IntegrityError as error:
        session.rollback()
        raise DuplicateEventError("event_id already exists") from error
    return [_event_read(row) for row in rows]


def list_events(session: Session, journey_id: UUID) -> list[JourneyEvent]:
    get_journey_row(session, journey_id)
    rows = session.scalars(
        select(EventRow).where(EventRow.journey_id == str(journey_id)).order_by(EventRow.sequence)
    ).all()
    return [_event_read(row) for row in rows]


def complete_journey(session: Session, journey_id: UUID, data: JourneyComplete) -> JourneyRead:
    journey = get_journey_row(session, journey_id)
    completed_at: datetime = utc_now()
    event_type = "journey.completed" if data.status == "completed" else f"journey.{data.status}"
    append_events(
        session,
        journey_id,
        [EventCreate(event_type=event_type, source="api", payload=data.model_dump(mode="json"))],
    )
    journey.status = data.status
    journey.outcome_status = data.outcome_status
    journey.completed_at = completed_at
    if data.metadata:
        journey.metadata_json = {**journey.metadata_json, **data.metadata}
    session.commit()
    session.refresh(journey)
    return _journey_read(journey)
