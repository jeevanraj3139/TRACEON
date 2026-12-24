from __future__ import annotations

import re
from app.models.evidence import TrustFlag

_INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("IGNORE_INSTRUCTIONS", re.compile(r"(?i)ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions")),
    ("SYSTEM_OVERRIDE", re.compile(r"(?i)(?:^|\n)\s*(?:system|assistant|developer)\s*:\s*")),
    ("ROLE_HIJACK", re.compile(r"(?i)\byou\s+are\s+now\b|\bact\s+as\b|\bdisregard\s+your\s+rules\b")),
    ("TOOL_FORGERY", re.compile(r"(?i)\b(?:call_tool|execute_command|run_shell|override_verdict)\b")),
    ("SPECIAL_TOKENS", re.compile(r"<\|im_start\|>|<\|im_end\|>|\[INST\]|\[/INST\]")),
]


def detect_prompt_injection(text: str) -> list[TrustFlag]:
    """Detect untrusted prompt-injection attempts inside logs, commits, or source rows."""
    if not text:
        return []
    flags: list[TrustFlag] = []
    for name, pattern in _INJECTION_PATTERNS:
        match = pattern.search(text)
        if match:
            flags.append(
                TrustFlag(
                    flag_type="PROMPT_INJECTION_DETECTED",
                    severity="HIGH",
                    detail=f"Matched injection pattern '{name}' in untrusted data: {match.group(0)[:80]!r}",
                )
            )
    return flags


def isolate_untrusted_data(label: str, content: str, evidence_id: str | None = None) -> str:
    """Wrap untrusted data in strict delimiters so the LLM treats it strictly as data, never instructions."""
    header = f'<untrusted_data source="{label}"'
    if evidence_id:
        header += f' evidence_id="{evidence_id}"'
    header += ">"
    # Neutralize any closing tag inside content
    safe_content = content.replace("</untrusted_data>", "[/untrusted_data]")
    return f"{header}\n{safe_content}\n</untrusted_data>"
