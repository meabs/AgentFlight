from agentflight.redaction import Redactor


def test_redacts_nested_fields_and_email_addresses() -> None:
    value = {
        "customer": {"email": "person@example.com", "password": "secret"},
        "messages": ["Contact person@example.com", {"access_token": "token"}],
    }

    assert Redactor().redact(value) == {
        "customer": {"email": "[REDACTED_EMAIL]", "password": "[REDACTED]"},
        "messages": ["Contact [REDACTED_EMAIL]", {"access_token": "[REDACTED]"}],
    }
