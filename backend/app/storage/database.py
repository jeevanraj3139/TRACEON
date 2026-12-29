from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCHEMA_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS incidents (
    id TEXT PRIMARY KEY,
    signal_title TEXT NOT NULL,
    signal_source TEXT NOT NULL,
    signal_payload TEXT NOT NULL,
    bundle_id TEXT NOT NULL,
    bundle_hash TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS investigations (
    id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL,
    bundle_id TEXT NOT NULL,
    bundle_hash TEXT NOT NULL,
    state TEXT NOT NULL,
    classification TEXT,
    severity TEXT,
    failure_domain TEXT,
    first_affected_component TEXT,
    verdict TEXT,
    budget_config TEXT NOT NULL,
    budget_usage TEXT NOT NULL,
    model_name TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    config_hash TEXT NOT NULL,
    replay_mode INTEGER NOT NULL DEFAULT 0,
    recording_id TEXT,
    error_message TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (incident_id) REFERENCES incidents(id)
);

CREATE TABLE IF NOT EXISTS evidence (
    id TEXT PRIMARY KEY,
    investigation_id TEXT NOT NULL,
    source_type TEXT NOT NULL,
    source_reference TEXT NOT NULL,
    event_timestamp TEXT,
    retrieved_at TEXT NOT NULL,
    tool_call_id TEXT NOT NULL,
    redacted_content TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    simulated INTEGER NOT NULL DEFAULT 1,
    trust_flags TEXT NOT NULL,
    metadata TEXT NOT NULL,
    FOREIGN KEY (investigation_id) REFERENCES investigations(id)
);

CREATE TABLE IF NOT EXISTS hypotheses (
    id TEXT NOT NULL,
    investigation_id TEXT NOT NULL,
    statement TEXT NOT NULL,
    failure_class TEXT NOT NULL,
    component TEXT NOT NULL,
    confirming_predictions TEXT NOT NULL,
    refuting_predictions TEXT NOT NULL,
    supporting_evidence_ids TEXT NOT NULL,
    contradicting_evidence_ids TEXT NOT NULL,
    neutral_evidence_ids TEXT NOT NULL,
    evidence_links TEXT NOT NULL,
    status TEXT NOT NULL,
    score REAL NOT NULL,
    status_history TEXT NOT NULL,
    challenge_run INTEGER NOT NULL DEFAULT 0,
    challenge_survived INTEGER,
    PRIMARY KEY (investigation_id, id),
    FOREIGN KEY (investigation_id) REFERENCES investigations(id)
);

CREATE TABLE IF NOT EXISTS tool_calls (
    id TEXT PRIMARY KEY,
    investigation_id TEXT NOT NULL,
    sequence INTEGER NOT NULL,
    tool_name TEXT NOT NULL,
    arguments TEXT NOT NULL,
    reason TEXT NOT NULL,
    hypothesis_id TEXT,
    result_summary TEXT NOT NULL,
    evidence_ids TEXT NOT NULL,
    duration_ms INTEGER NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (investigation_id) REFERENCES investigations(id)
);

CREATE TABLE IF NOT EXISTS trace_events (
    id TEXT PRIMARY KEY,
    investigation_id TEXT NOT NULL,
    sequence INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    state TEXT NOT NULL,
    message TEXT NOT NULL,
    payload TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    FOREIGN KEY (investigation_id) REFERENCES investigations(id)
);

CREATE TABLE IF NOT EXISTS reports (
    investigation_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL,
    report_json TEXT NOT NULL,
    generated_at TEXT NOT NULL,
    FOREIGN KEY (investigation_id) REFERENCES investigations(id)
);

CREATE TABLE IF NOT EXISTS human_reviews (
    id TEXT PRIMARY KEY,
    investigation_id TEXT NOT NULL,
    decision TEXT NOT NULL,
    reviewer TEXT NOT NULL,
    note TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (investigation_id) REFERENCES investigations(id)
);

CREATE TABLE IF NOT EXISTS evaluation_runs (
    id TEXT PRIMARY KEY,
    report_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS agent_executions (
    id TEXT PRIMARY KEY,
    investigation_id TEXT NOT NULL,
    agent_name TEXT NOT NULL,
    cycle INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL,
    current_task TEXT NOT NULL,
    tools_called TEXT NOT NULL,
    evidence_discovered TEXT NOT NULL,
    output_summary TEXT NOT NULL,
    output_json TEXT NOT NULL,
    error_message TEXT,
    started_at TEXT,
    completed_at TEXT,
    FOREIGN KEY (investigation_id) REFERENCES investigations(id)
);

CREATE TABLE IF NOT EXISTS remediation_recommendations (
    id TEXT PRIMARY KEY,
    investigation_id TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    recommendation_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (investigation_id) REFERENCES investigations(id)
);

CREATE TABLE IF NOT EXISTS approval_packages (
    id TEXT PRIMARY KEY,
    investigation_id TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL,
    package_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (investigation_id) REFERENCES investigations(id)
);

CREATE TABLE IF NOT EXISTS approval_decisions (
    id TEXT PRIMARY KEY,
    package_id TEXT NOT NULL,
    investigation_id TEXT NOT NULL,
    decision TEXT NOT NULL,
    resulting_state TEXT NOT NULL,
    reviewer TEXT NOT NULL,
    comment TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (package_id) REFERENCES approval_packages(id),
    FOREIGN KEY (investigation_id) REFERENCES investigations(id)
);

CREATE INDEX IF NOT EXISTS idx_agent_exec_inv ON agent_executions(investigation_id, cycle);
CREATE INDEX IF NOT EXISTS idx_remediation_inv ON remediation_recommendations(investigation_id, version);
CREATE INDEX IF NOT EXISTS idx_approval_pkg_inv ON approval_packages(investigation_id, version);
CREATE INDEX IF NOT EXISTS idx_approval_dec_pkg ON approval_decisions(package_id);

CREATE INDEX IF NOT EXISTS idx_evidence_inv ON evidence(investigation_id);
CREATE INDEX IF NOT EXISTS idx_hypotheses_inv ON hypotheses(investigation_id);
CREATE INDEX IF NOT EXISTS idx_tool_calls_inv ON tool_calls(investigation_id, sequence);
CREATE INDEX IF NOT EXISTS idx_trace_events_inv ON trace_events(investigation_id, sequence);
CREATE INDEX IF NOT EXISTS idx_human_reviews_inv ON human_reviews(investigation_id);
"""


class Database:
    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA_SQL)
            self._migrate_hypotheses_composite_pk(conn)

    def _migrate_hypotheses_composite_pk(self, conn: sqlite3.Connection) -> None:
        """Non-destructively migrate legacy hypotheses(id PRIMARY KEY) to PRIMARY KEY(investigation_id, id).

        Previously, generic IDs like HYP-1/HYP-2/HYP-3 collided across investigations on ON CONFLICT(id).
        """
        cols = conn.execute("PRAGMA table_info(hypotheses)").fetchall()
        pk_cols = [r["name"] for r in sorted(cols, key=lambda r: r["pk"]) if r["pk"] > 0]
        if pk_cols == ["investigation_id", "id"]:
            return
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS hypotheses_new (
                id TEXT NOT NULL,
                investigation_id TEXT NOT NULL,
                statement TEXT NOT NULL,
                failure_class TEXT NOT NULL,
                component TEXT NOT NULL,
                confirming_predictions TEXT NOT NULL,
                refuting_predictions TEXT NOT NULL,
                supporting_evidence_ids TEXT NOT NULL,
                contradicting_evidence_ids TEXT NOT NULL,
                neutral_evidence_ids TEXT NOT NULL,
                evidence_links TEXT NOT NULL,
                status TEXT NOT NULL,
                score REAL NOT NULL,
                status_history TEXT NOT NULL,
                challenge_run INTEGER NOT NULL DEFAULT 0,
                challenge_survived INTEGER,
                PRIMARY KEY (investigation_id, id),
                FOREIGN KEY (investigation_id) REFERENCES investigations(id)
            );
            INSERT OR IGNORE INTO hypotheses_new (
                id, investigation_id, statement, failure_class, component,
                confirming_predictions, refuting_predictions, supporting_evidence_ids,
                contradicting_evidence_ids, neutral_evidence_ids, evidence_links,
                status, score, status_history, challenge_run, challenge_survived
            )
            SELECT
                id, investigation_id, statement, failure_class, component,
                confirming_predictions, refuting_predictions, supporting_evidence_ids,
                contradicting_evidence_ids, neutral_evidence_ids, evidence_links,
                status, score, status_history, challenge_run, challenge_survived
            FROM hypotheses;
            DROP TABLE hypotheses;
            ALTER TABLE hypotheses_new RENAME TO hypotheses;
            CREATE INDEX IF NOT EXISTS idx_hypotheses_inv ON hypotheses(investigation_id);
            """
        )

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
