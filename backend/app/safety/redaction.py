from __future__ import annotations

import re
from typing import Tuple

from app.models.evidence import TrustFlag

# Ordered patterns from most specific to general
_REDACTION_RULES: list[tuple[str, re.Pattern[str], str, str]] = [
    (
        "CONNECTION_STRING",
        re.compile(r"(?i)\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp|mssql)://[^\s'\"`<>]+"),
        "[REDACTED_CONNECTION_STRING]",
        "REDACTED_SECRET",
    ),
    (
        "AWS_KEY",
        re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
        "[REDACTED_API_KEY]",
        "REDACTED_SECRET",
    ),
    (
        "API_TOKEN_PREFIX",
        re.compile(r"\b(?:nvapi-|sk-|ghp_|xoxb-|AIza)[A-Za-z0-9_\-]{12,}\b"),
        "[REDACTED_API_KEY]",
        "REDACTED_SECRET",
    ),
    (
        "SECRET_KV",
        re.compile(
            r"(?i)\b(api[_-]?key|secret|password|passwd|pwd|token|bearer|access[_-]?token|private[_-]?key)\b\s*[:=]\s*['\"]?([^\s'\",;}{]{4,})['\"]?"
        ),
        r"\1=[REDACTED_SECRET]",
        "REDACTED_SECRET",
    ),
    (
        "EMAIL",
        re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
        "REDACTED_PII",
    ),
    (
        "PHONE",
        re.compile(r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}(?!\d)"),
        "[REDACTED_PHONE]",
        "REDACTED_PII",
    ),
    (
        "SSN",
        re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
        "[REDACTED_SSN]",
        "REDACTED_PII",
    ),
]


def redact_text(text: str) -> Tuple[str, list[TrustFlag]]:
    """Mask secrets, keys, connection strings, and PII before storage, LLM, logs, or UI."""
    if not text:
        return text, []

    redacted = text
    flags: list[TrustFlag] = []
    seen_types: set[str] = set()

    for rule_name, pattern, replacement, flag_type in _REDACTION_RULES:
        new_text, count = pattern.subn(replacement, redacted)
        if count > 0:
            redacted = new_text
            if rule_name not in seen_types:
                seen_types.add(rule_name)
                flags.append(
                    TrustFlag(
                        flag_type=flag_type,
                        severity="INFO",
                        detail=f"Masked {count} {rule_name.lower()} occurrence(s) prior to persistence/LLM.",
                    )
                )

    return redacted, flags
