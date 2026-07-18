from fastapi.testclient import TestClient

from agentflight.sdk import Recorder


def test_sdk_records_and_redacts_a_journey(client: TestClient) -> None:
    recorder = Recorder("http://testserver", app_name="sdk-demo", client=client)

    with recorder.journey(user_prompt="Email me at person@example.com") as journey:
        journey.record(
            "tool.invocation.requested",
            {"tool_name": "send_email", "arguments": {"access_token": "secret"}},
        )

    detail = client.get(f"/v1/journeys/{journey.journey_id}").json()
    assert detail["journey"]["user_prompt"] == "Email me at [REDACTED_EMAIL]"
    assert detail["events"][1]["payload"]["arguments"]["access_token"] == "[REDACTED]"
