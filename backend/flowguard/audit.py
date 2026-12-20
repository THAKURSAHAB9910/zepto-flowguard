"""SQLite + JSONL append-only audit trail and run persistence."""
from __future__ import annotations

from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
from typing import Iterator, List, Optional

from backend.flowguard.evidence import redact_secrets
from backend.flowguard.models import AuditEvent, PipelineRun


class AuditStore:
    """Persists PipelineRun snapshots and immutable AuditEvent logs."""

    def __init__(self, db_path: Path, jsonl_path: Path) -> None:
        self.db_path = db_path
        self.jsonl_path = jsonl_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.jsonl_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    contract_name TEXT NOT NULL,
                    current_state TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_events (
                    event_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    from_state TEXT,
                    to_state TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    message TEXT NOT NULL,
                    metadata_json TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def save_run(self, run: PipelineRun) -> None:
        payload_json = redact_secrets(run.model_dump_json())
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO runs (run_id, created_at, updated_at, contract_name, current_state, payload_json)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    updated_at=excluded.updated_at,
                    current_state=excluded.current_state,
                    payload_json=excluded.payload_json
                """,
                (
                    run.run_id,
                    run.created_at,
                    run.updated_at,
                    run.contract_name,
                    run.current_state.value,
                    payload_json,
                ),
            )
            conn.commit()

    def get_run(self, run_id: str) -> Optional[PipelineRun]:
        with self._connect() as conn:
            row = conn.execute("SELECT payload_json FROM runs WHERE run_id = ?", (run_id,)).fetchone()
        if not row:
            return None
        return PipelineRun.model_validate_json(row["payload_json"])

    def list_runs(self, limit: int = 50) -> List[PipelineRun]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT payload_json FROM runs ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [PipelineRun.model_validate_json(r["payload_json"]) for r in rows]

    def append_event(self, event: AuditEvent) -> None:
        clean_msg = redact_secrets(event.message)
        clean_meta = redact_secrets(json.dumps(event.metadata))
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO audit_events
                    (event_id, run_id, timestamp, from_state, to_state, actor, message, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.run_id,
                    event.timestamp,
                    event.from_state.value if event.from_state else None,
                    event.to_state.value,
                    event.actor,
                    clean_msg,
                    clean_meta,
                ),
            )
            conn.commit()
        with self.jsonl_path.open("a", encoding="utf-8") as fh:
            fh.write(redact_secrets(event.model_dump_json()) + "\n")

    def list_events(self, run_id: Optional[str] = None, limit: int = 200) -> List[AuditEvent]:
        with self._connect() as conn:
            if run_id:
                rows = conn.execute(
                    "SELECT * FROM audit_events WHERE run_id = ? ORDER BY timestamp ASC LIMIT ?",
                    (run_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM audit_events ORDER BY timestamp DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        events: List[AuditEvent] = []
        for r in rows:
            events.append(
                AuditEvent(
                    event_id=r["event_id"],
                    run_id=r["run_id"],
                    timestamp=r["timestamp"],
                    from_state=r["from_state"],
                    to_state=r["to_state"],
                    actor=r["actor"],
                    message=r["message"],
                    metadata=json.loads(r["metadata_json"]),
                )
            )
        return events
