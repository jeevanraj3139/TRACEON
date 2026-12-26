from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from app.models.evidence import Evidence
from app.safety.injection import isolate_untrusted_data


class LLMErrorKind(str, Enum):
    CONTEXT_OVERFLOW = "CONTEXT_OVERFLOW"
    OUTPUT_LIMIT = "OUTPUT_LIMIT"
    RATE_LIMIT = "RATE_LIMIT"
    AUTH_ERROR = "AUTH_ERROR"
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
    TRANSIENT = "TRANSIENT"
    OTHER = "OTHER"


@dataclass(frozen=True)
class LLMErrorClassification:
    kind: LLMErrorKind
    retryable: bool
    message: str
    retry_after_seconds: float | None = None


@dataclass(frozen=True)
class StageTokenBudget:
    total_max_tokens: int
    observe_detect_soft_cap: int
    investigate_soft_cap: int
    diagnose_reserve_tokens: int


@dataclass(frozen=True)
class DiagnoseContextPacket:
    text: str
    included_evidence_ids: list[str] = field(default_factory=list)
    dropped_duplicate_count: int = 0
    compaction_level: int = 0
    estimated_tokens: int = 0


def estimate_tokens(text: str) -> int:
    """Conservative token estimate (~3.5 chars per token for JSON/log payloads)."""
    if not text:
        return 0
    return max(1, int(len(text) / 3.5) + 1)


def compute_stage_token_budgets(
    max_tokens: int,
    diagnose_reserve_tokens: int = 40000,
) -> StageTokenBudget:
    """Allocate explicit per-stage token caps so DIAGNOSE always retains reserved capacity."""
    total = max(1000, int(max_tokens))
    # Cap reserve so it never exceeds 40% of total budget on small test budgets
    reserve = min(int(diagnose_reserve_tokens), max(0, int(total * 0.40)))
    if total >= 20000 and reserve < min(12000, int(total * 0.25)):
        reserve = min(12000, int(total * 0.25))
    available_before_diagnose = max(1, total - reserve)
    observe_cap = max(1, int(available_before_diagnose * 0.35))
    investigate_cap = available_before_diagnose
    return StageTokenBudget(
        total_max_tokens=total,
        observe_detect_soft_cap=observe_cap,
        investigate_soft_cap=investigate_cap,
        diagnose_reserve_tokens=reserve,
    )


def validate_outbound_prompt(
    prompt: str,
    max_output_tokens: int,
    context_window: int,
    safety_margin_tokens: int = 2048,
) -> tuple[bool, int, int]:
    """Return (fits, estimated_input_tokens, available_input_tokens)."""
    est_in = estimate_tokens(prompt)
    available = max(1, context_window - max_output_tokens - safety_margin_tokens)
    return (est_in <= available, est_in, available)


def _extract_retry_after(text: str) -> float | None:
    match = re.search(r"retry[-_\s]?after[:=\s]+(\d+(?:\.\d+)?)", text, re.IGNORECASE)
    if match:
        try:
            return min(30.0, max(0.5, float(match.group(1))))
        except ValueError:
            return None
    return None


def classify_llm_error(exc: Exception) -> LLMErrorClassification:
    """Classify provider/runtime exceptions accurately without mislabeling unrelated failures."""
    msg = str(exc)
    low = msg.lower()

    # Check authentication / model errors first (never retryable)
    if any(tok in low for tok in ("401", "403", "unauthorized", "invalid api key", "authentication failed", "forbidden")):
        return LLMErrorClassification(kind=LLMErrorKind.AUTH_ERROR, retryable=False, message=msg)

    if any(tok in low for tok in ("404", "410", "model not found", "end-of-life", "is unavailable")):
        return LLMErrorClassification(kind=LLMErrorKind.MODEL_UNAVAILABLE, retryable=False, message=msg)

    # Check rate limit
    if any(tok in low for tok in ("429", "rate limit", "rate_limit", "too many requests", "quota exceeded")):
        return LLMErrorClassification(
            kind=LLMErrorKind.RATE_LIMIT,
            retryable=True,
            message=msg,
            retry_after_seconds=_extract_retry_after(msg),
        )

    # Check output-limit / max_tokens parameter errors
    if any(
        tok in low
        for tok in (
            "max_tokens",
            "max_completion_tokens",
            "output token",
            "completion_tokens",
            "finish_reason=length",
            "length limit",
        )
    ) and not any(tok in low for tok in ("context length", "context_length", "prompt is too long", "maximum context")):
        return LLMErrorClassification(kind=LLMErrorKind.OUTPUT_LIMIT, retryable=True, message=msg)

    # Check context-overflow errors
    if any(
        tok in low
        for tok in (
            "context_length_exceeded",
            "context length",
            "maximum context",
            "context window",
            "prompt is too long",
            "input tokens",
            "too many tokens",
            "token limit",
            "exceeds the model",
            "request too large",
        )
    ):
        return LLMErrorClassification(kind=LLMErrorKind.CONTEXT_OVERFLOW, retryable=True, message=msg)

    # Check transient transport/server issues
    if any(tok in low for tok in ("timeout", "timed out", "502", "503", "504", "bad gateway", "service unavailable", "connection reset", "temporarily unavailable")):
        return LLMErrorClassification(kind=LLMErrorKind.TRANSIENT, retryable=True, message=msg)

    return LLMErrorClassification(kind=LLMErrorKind.OTHER, retryable=False, message=msg)


def _normalize_content(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def deduplicate_evidence(evidence_map: dict[str, Evidence]) -> tuple[list[Evidence], int]:
    """Deduplicate evidence by stable ID and exact same-source content hash.

    Never merges distinct source observations or contradictory evidence.
    """
    seen_ids: set[str] = set()
    seen_source_hashes: set[tuple[str, str, str]] = set()
    unique: list[Evidence] = []
    dropped = 0

    for ev_id, ev in evidence_map.items():
        stable_id = ev.id or ev_id
        if stable_id in seen_ids:
            dropped += 1
            continue
        seen_ids.add(stable_id)

        norm_hash = ev.content_hash or hashlib.sha256(_normalize_content(ev.redacted_content).encode("utf-8")).hexdigest()
        source_key = (ev.source_type, ev.source_reference, norm_hash)
        if source_key in seen_source_hashes:
            dropped += 1
            continue
        seen_source_hashes.add(source_key)
        unique.append(ev)

    return unique, dropped


def _truncate_clean(text: str, max_chars: int) -> str:
    cleaned = _normalize_content(text)
    if len(cleaned) <= max_chars:
        return cleaned
    if max_chars <= 20:
        return cleaned[:max_chars]
    return cleaned[: max_chars - 15].rstrip() + " ...[truncated]"


def compact_evidence_packet(
    evidence_map: dict[str, Evidence],
    priority_ids: set[str] | None = None,
    max_chars: int = 8000,
    per_item_chars: int = 400,
) -> tuple[str, list[str], int]:
    """Build a bounded, deduplicated, <untrusted_data>-isolated evidence summary for agent prompts.

    Original full evidence records remain untouched in storage and runtime.all_evidence.
    """
    unique, dropped = deduplicate_evidence(evidence_map)
    priority = priority_ids or set()

    # Order: explicitly cited evidence first, then records with error/injection cues, then remaining
    def _sort_key(ev: Evidence) -> tuple[int, int, str]:
        is_cited = 0 if ev.id in priority else 1
        low = (ev.redacted_content or "").lower()
        has_signal = 0 if any(k in low for k in ("error", "fail", "exception", "429", "5xx", "500", "timeout", "null", "drift", "denied")) else 1
        return (is_cited, has_signal, ev.id)

    ordered = sorted(unique, key=_sort_key)
    blocks: list[str] = []
    included_ids: list[str] = []
    used_chars = 0

    for ev in ordered:
        snippet = _truncate_clean(ev.redacted_content, per_item_chars)
        ts = ev.event_timestamp.isoformat() if hasattr(ev.event_timestamp, "isoformat") and ev.event_timestamp else str(ev.event_timestamp)
        flags = f" flags={[f.flag_type for f in ev.trust_flags]}" if ev.trust_flags else ""
        header = f"[{ev.source_reference}] ts={ts}{flags} hash={ev.content_hash[:8] if ev.content_hash else 'n/a'} | "
        block = isolate_untrusted_data(ev.source_type, f"{header}{snippet}", ev.id)

        if blocks and used_chars + len(block) + 1 > max_chars:
            # Always keep a compact reference line for remaining cited IDs so references aren't lost
            if ev.id in priority:
                ref_line = f"- {ev.id} ({ev.source_type} @ {ev.source_reference}, ts={ts})"
                if used_chars + len(ref_line) + 1 <= max_chars + 400:
                    blocks.append(ref_line)
                    included_ids.append(ev.id)
                    used_chars += len(ref_line) + 1
            continue

        blocks.append(block)
        included_ids.append(ev.id)
        used_chars += len(block) + 1

    return "\n".join(blocks), included_ids, dropped


def build_diagnose_packet(
    detection: Any,
    investigation: Any,
    evidence_map: dict[str, Evidence],
    max_total_chars: int = 12000,
    compaction_level: int = 0,
) -> DiagnoseContextPacket:
    """Build a compact, structured diagnostic packet instead of raw full investigation history."""
    level = max(0, min(2, compaction_level))
    if level == 0:
        ev_max_chars, ev_per_item, obs_limit, desc_limit = 6500, 380, 6, 260
    elif level == 1:
        ev_max_chars, ev_per_item, obs_limit, desc_limit = 3800, 220, 4, 180
    else:
        ev_max_chars, ev_per_item, obs_limit, desc_limit = 2000, 130, 3, 120

    ev_max_chars = min(ev_max_chars, max(1200, max_total_chars - 3500))

    priority_ids: set[str] = set()
    if getattr(detection, "evidence_ids", None):
        priority_ids.update(detection.evidence_ids)
    for h in getattr(investigation, "hypotheses", []) or []:
        priority_ids.update(getattr(h, "supporting_evidence", []) or [])
        priority_ids.update(getattr(h, "contradicting_evidence", []) or [])

    # Compact detection summary
    det_summary = {
        "incident_id": detection.incident_id,
        "classification": getattr(detection.classification, "value", str(detection.classification)),
        "failure_domain": getattr(detection.failure_domain, "value", str(detection.failure_domain)),
        "severity": getattr(detection.severity, "value", str(detection.severity)),
        "first_affected_component": detection.first_affected_component,
        "related_components": list(detection.related_components or [])[:6],
        "incident_start_time": detection.incident_start_time,
        "initial_observations": [_truncate_clean(o, 180) for o in (detection.initial_observations or [])[:obs_limit]],
        "evidence_ids": [eid for eid in (detection.evidence_ids or []) if eid in evidence_map][:12],
        "uncertainty": _truncate_clean(detection.uncertainty or "", 200),
    }

    # Compact hypotheses summary (no duplicate raw payloads)
    hyp_summaries = []
    for h in (investigation.hypotheses or [])[:8]:
        hyp_summaries.append(
            {
                "id": h.hypothesis_id,
                "domain": h.failure_domain,
                "component": h.component,
                "status": getattr(h.status, "value", str(h.status)),
                "confidence": round(float(h.confidence_score), 3),
                "description": _truncate_clean(h.description, desc_limit),
                "supporting_evidence": [eid for eid in (h.supporting_evidence or []) if eid in evidence_map][:10],
                "contradicting_evidence": [eid for eid in (h.contradicting_evidence or []) if eid in evidence_map][:10],
            }
        )

    inv_summary: dict[str, Any] = {
        "hypotheses": hyp_summaries,
        "supported": list(investigation.supported_hypotheses or [])[:8],
        "rejected": list(investigation.rejected_hypotheses or [])[:8],
        "unresolved": list(investigation.unresolved_hypotheses or [])[:8],
        "contradictory_evidence": [eid for eid in (investigation.contradictory_evidence or []) if eid in evidence_map][:10],
        "missing_information": [_truncate_clean(m, 140) for m in (investigation.missing_information or [])[:6]],
    }
    if level == 0 and getattr(investigation, "dependency_relationships", None):
        inv_summary["dependencies"] = [_truncate_clean(d, 120) for d in investigation.dependency_relationships[:8]]
    if level <= 1 and getattr(investigation, "suggested_diagnostic_focus", None):
        inv_summary["focus"] = _truncate_clean(investigation.suggested_diagnostic_focus, 200)

    ev_text, included_ids, dropped = compact_evidence_packet(
        evidence_map=evidence_map,
        priority_ids=priority_ids,
        max_chars=ev_max_chars,
        per_item_chars=ev_per_item,
    )

    text = (
        f"### Incident Summary\n{json.dumps(det_summary, separators=(',', ':'))}\n\n"
        f"### Hypotheses & Investigation Findings\n{json.dumps(inv_summary, separators=(',', ':'))}\n\n"
        f"### Deduplicated Evidence Packet ({len(included_ids)} shown, {dropped} duplicates skipped, full records persisted)\n"
        f"{ev_text}"
    )

    return DiagnoseContextPacket(
        text=text,
        included_evidence_ids=included_ids,
        dropped_duplicate_count=dropped,
        compaction_level=level,
        estimated_tokens=estimate_tokens(text),
    )

