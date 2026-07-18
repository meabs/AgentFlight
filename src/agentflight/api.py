from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from agentflight.database import Base, engine, get_session
from agentflight.models import (
    EventBatchCreate,
    JourneyComplete,
    JourneyCreate,
    JourneyDetail,
    JourneyEvent,
    JourneyRead,
)
from agentflight.repository import (
    DuplicateEventError,
    JourneyNotFoundError,
    append_events,
    complete_journey,
    create_journey,
    get_journey,
    list_events,
    list_journeys,
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="AgentFlight API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-AgentFlight-Key"],
)
SessionDependency = Annotated[Session, Depends(get_session)]


def authenticate(x_agentflight_key: str | None = Header(default=None)) -> None:
    required = os.getenv("AGENTFLIGHT_API_KEY")
    if required and x_agentflight_key != required:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid API key")


def translate_not_found(error: JourneyNotFoundError) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"journey {error} not found")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/v1/journeys",
    response_model=JourneyRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(authenticate)],
)
def post_journey(data: JourneyCreate, session: SessionDependency) -> JourneyRead:
    return create_journey(session, data)


@app.get("/v1/journeys", response_model=list[JourneyRead], dependencies=[Depends(authenticate)])
def get_journeys(
    session: SessionDependency,
    app_name: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[JourneyRead]:
    return list_journeys(session, app_name=app_name, limit=limit, offset=offset)


@app.get(
    "/v1/journeys/{journey_id}",
    response_model=JourneyDetail,
    dependencies=[Depends(authenticate)],
)
def get_journey_detail(journey_id: UUID, session: SessionDependency) -> JourneyDetail:
    try:
        return JourneyDetail(
            journey=get_journey(session, journey_id), events=list_events(session, journey_id)
        )
    except JourneyNotFoundError as error:
        raise translate_not_found(error) from error


@app.post(
    "/v1/journeys/{journey_id}/events",
    response_model=list[JourneyEvent],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(authenticate)],
)
def post_events(
    journey_id: UUID, data: EventBatchCreate, session: SessionDependency
) -> list[JourneyEvent]:
    try:
        events = append_events(session, journey_id, data.events)
        session.commit()
        return events
    except JourneyNotFoundError as error:
        raise translate_not_found(error) from error
    except DuplicateEventError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from error


@app.post(
    "/v1/journeys/{journey_id}/complete",
    response_model=JourneyRead,
    dependencies=[Depends(authenticate)],
)
def post_complete(
    journey_id: UUID, data: JourneyComplete, session: SessionDependency
) -> JourneyRead:
    try:
        return complete_journey(session, journey_id, data)
    except JourneyNotFoundError as error:
        raise translate_not_found(error) from error


def run() -> None:
    import uvicorn

    uvicorn.run("agentflight.api:app", host="127.0.0.1", port=8000)
