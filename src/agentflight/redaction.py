from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

DEFAULT_FIELDS = frozenset(
    {"password", "access_token", "refresh_token", "authorization", "card_number", "security_code"}
)


@dataclass(frozen=True)
class RegexRule:
    pattern: str
    replacement: str


@dataclass
class Redactor:
    fields: set[str] = field(default_factory=lambda: set(DEFAULT_FIELDS))
    regex_rules: list[RegexRule] = field(
        default_factory=lambda: [
            RegexRule(
                pattern=r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
                replacement="[REDACTED_EMAIL]",
            )
        ]
    )
    replacement: str = "[REDACTED]"

    def redact(self, value: Any) -> Any:
        if isinstance(value, dict):
            return {
                key: self.replacement if key.lower() in self.fields else self.redact(item)
                for key, item in value.items()
            }
        if isinstance(value, list):
            return [self.redact(item) for item in value]
        if isinstance(value, tuple):
            return tuple(self.redact(item) for item in value)
        if isinstance(value, str):
            redacted = value
            for rule in self.regex_rules:
                redacted = re.sub(rule.pattern, rule.replacement, redacted)
            return redacted
        return value
