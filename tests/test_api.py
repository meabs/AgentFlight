from fastapi.testclient import TestClient


def test_complete_journey_timeline_is_ordered(client: TestClient) -> None:
    created = client.post(
        "/v1/journeys",
        json={
            "app_name": "crime-demo",
            "user_prompt": "Show crime trends around Chester",
            "intended_outcome": "Find recent crime trends in Chester",
        },
    )
    assert created.status_code == 201
    journey_id = created.json()["journey_id"]

    appended = client.post(
        f"/v1/journeys/{journey_id}/events",
        json={
            "events": [
                {"event_type": "model.requested", "payload": {"model": "test-model"}},
                {
                    "event_type": "tool.invocation.completed",
                    "payload": {"tool_name": "area_crime_summary", "latency_ms": 12},
                },
            ]
        },
    )
    assert appended.status_code == 201
    assert [event["sequence"] for event in appended.json()] == [2, 3]

    completed = client.post(
        f"/v1/journeys/{journey_id}/complete",
        json={"status": "completed", "outcome_status": "passed"},
    )
    assert completed.status_code == 200
    assert completed.json()["event_count"] == 4

    detail = client.get(f"/v1/journeys/{journey_id}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["journey"]["outcome_status"] == "passed"
    assert [event["event_type"] for event in body["events"]] == [
        "journey.started",
        "model.requested",
        "tool.invocation.completed",
        "journey.completed",
    ]


def test_unknown_journey_returns_404(client: TestClient) -> None:
    response = client.get("/v1/journeys/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404


def test_rejects_invalid_event_name(client: TestClient) -> None:
    created = client.post("/v1/journeys", json={"app_name": "demo", "user_prompt": "Do something"})
    response = client.post(
        f"/v1/journeys/{created.json()['journey_id']}/events",
        json={"events": [{"event_type": "invalid"}]},
    )
    assert response.status_code == 422
