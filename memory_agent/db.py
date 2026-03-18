from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from memory_agent.config import settings
from memory_agent.models import (
    DiagnosisRunRecord,
    HistoricalCaseMemoryCreate,
    HistoricalCaseMemoryRecord,
    PatternConsolidationCreate,
    PatternConsolidationRecord,
    StatusResponse,
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class MemoryDB:
    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = Path(db_path or settings.db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS case_memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    source TEXT NOT NULL DEFAULT '',
                    raw_text TEXT NOT NULL,
                    summary TEXT NOT NULL DEFAULT '',
                    pattern_hint TEXT NOT NULL DEFAULT '',
                    products TEXT NOT NULL DEFAULT '[]',
                    resource_types TEXT NOT NULL DEFAULT '[]',
                    symptoms TEXT NOT NULL DEFAULT '[]',
                    error_codes TEXT NOT NULL DEFAULT '[]',
                    impact_scope TEXT NOT NULL DEFAULT '',
                    trigger_conditions TEXT NOT NULL DEFAULT '[]',
                    evidence TEXT NOT NULL DEFAULT '[]',
                    preconditions TEXT NOT NULL DEFAULT '[]',
                    root_cause TEXT NOT NULL DEFAULT '',
                    verification_steps TEXT NOT NULL DEFAULT '[]',
                    fix_actions TEXT NOT NULL DEFAULT '[]',
                    signature TEXT NOT NULL,
                    consolidated INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                CREATE UNIQUE INDEX IF NOT EXISTS idx_case_memories_signature
                ON case_memories(signature);

                CREATE TABLE IF NOT EXISTS pattern_consolidations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    pattern TEXT NOT NULL DEFAULT '',
                    summary TEXT NOT NULL,
                    insight TEXT NOT NULL,
                    source_ids TEXT NOT NULL DEFAULT '[]',
                    signals TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS diagnosis_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    incident_title TEXT NOT NULL DEFAULT '',
                    incident_snapshot TEXT NOT NULL DEFAULT '{}',
                    result TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                );
                """
            )

    def create_memory(self, payload: HistoricalCaseMemoryCreate) -> HistoricalCaseMemoryRecord:
        created_at = utc_now()
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO case_memories (
                    title, source, raw_text, summary, pattern_hint, products, resource_types,
                    symptoms, error_codes, impact_scope, trigger_conditions, evidence,
                    preconditions, root_cause, verification_steps, fix_actions, signature,
                    consolidated, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (
                    payload.title,
                    payload.source,
                    payload.raw_text,
                    payload.summary,
                    payload.pattern_hint,
                    json.dumps(payload.products, ensure_ascii=False),
                    json.dumps(payload.resource_types, ensure_ascii=False),
                    json.dumps(payload.symptoms, ensure_ascii=False),
                    json.dumps(payload.error_codes, ensure_ascii=False),
                    payload.impact_scope,
                    json.dumps(payload.trigger_conditions, ensure_ascii=False),
                    json.dumps(payload.evidence, ensure_ascii=False),
                    json.dumps(payload.preconditions, ensure_ascii=False),
                    payload.root_cause,
                    json.dumps(payload.verification_steps, ensure_ascii=False),
                    json.dumps(payload.fix_actions, ensure_ascii=False),
                    payload.signature,
                    created_at,
                ),
            )
            memory_id = cursor.lastrowid
        return self.get_memory(memory_id)

    def get_memory(self, memory_id: int) -> HistoricalCaseMemoryRecord:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM case_memories WHERE id = ?", (memory_id,)).fetchone()
        if row is None:
            raise KeyError(f"memory {memory_id} not found")
        return self._row_to_memory(row)

    def memory_exists_by_signature(self, signature: str) -> Optional[HistoricalCaseMemoryRecord]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM case_memories WHERE signature = ?", (signature,)).fetchone()
        return self._row_to_memory(row) if row else None

    def list_memories(self, limit: int = 200) -> list[HistoricalCaseMemoryRecord]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM case_memories ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._row_to_memory(row) for row in rows]

    def list_unconsolidated(self, limit: int = 20) -> list[HistoricalCaseMemoryRecord]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM case_memories WHERE consolidated = 0 ORDER BY created_at ASC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._row_to_memory(row) for row in rows]

    def create_pattern_consolidation(self, payload: PatternConsolidationCreate) -> PatternConsolidationRecord:
        created_at = utc_now()
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO pattern_consolidations (title, pattern, summary, insight, source_ids, signals, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.title,
                    payload.pattern,
                    payload.summary,
                    payload.insight,
                    json.dumps(payload.source_ids, ensure_ascii=False),
                    json.dumps(payload.signals, ensure_ascii=False),
                    created_at,
                ),
            )
            placeholders = ",".join("?" for _ in payload.source_ids)
            conn.execute(
                f"UPDATE case_memories SET consolidated = 1 WHERE id IN ({placeholders})",
                payload.source_ids,
            )
            consolidation_id = cursor.lastrowid
        return self.get_pattern_consolidation(consolidation_id)

    def get_pattern_consolidation(self, consolidation_id: int) -> PatternConsolidationRecord:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM pattern_consolidations WHERE id = ?", (consolidation_id,)).fetchone()
        if row is None:
            raise KeyError(f"consolidation {consolidation_id} not found")
        return self._row_to_pattern_consolidation(row)

    def list_pattern_consolidations(self, limit: int = 100) -> list[PatternConsolidationRecord]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM pattern_consolidations ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._row_to_pattern_consolidation(row) for row in rows]

    def clear_all(self) -> dict:
        with self.connect() as conn:
            memories_deleted = conn.execute("SELECT COUNT(*) AS c FROM case_memories").fetchone()["c"]
            consolidations_deleted = conn.execute("SELECT COUNT(*) AS c FROM pattern_consolidations").fetchone()["c"]
            runs_deleted = conn.execute("SELECT COUNT(*) AS c FROM diagnosis_runs").fetchone()["c"]
            conn.execute("DELETE FROM case_memories")
            conn.execute("DELETE FROM pattern_consolidations")
            conn.execute("DELETE FROM diagnosis_runs")
        return {
            "status": "cleared",
            "memories_deleted": memories_deleted,
            "consolidations_deleted": consolidations_deleted,
            "runs_deleted": runs_deleted,
        }

    def create_diagnosis_run(self, incident_title: str, incident_snapshot: dict, result: dict) -> DiagnosisRunRecord:
        created_at = utc_now()
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO diagnosis_runs (incident_title, incident_snapshot, result, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    incident_title,
                    json.dumps(incident_snapshot, ensure_ascii=False),
                    json.dumps(result, ensure_ascii=False),
                    created_at,
                ),
            )
            run_id = cursor.lastrowid
        return self.get_diagnosis_run(run_id)

    def get_diagnosis_run(self, run_id: int) -> DiagnosisRunRecord:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM diagnosis_runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            raise KeyError(f"diagnosis run {run_id} not found")
        return self._row_to_run(row)

    def list_diagnosis_runs(self, limit: int = 100) -> list[DiagnosisRunRecord]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM diagnosis_runs ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._row_to_run(row) for row in rows]

    def status(self) -> StatusResponse:
        with self.connect() as conn:
            total_memories = conn.execute("SELECT COUNT(*) AS c FROM case_memories").fetchone()["c"]
            unconsolidated = conn.execute(
                "SELECT COUNT(*) AS c FROM case_memories WHERE consolidated = 0"
            ).fetchone()["c"]
            consolidations = conn.execute("SELECT COUNT(*) AS c FROM pattern_consolidations").fetchone()["c"]
            total_runs = conn.execute("SELECT COUNT(*) AS c FROM diagnosis_runs").fetchone()["c"]
        return StatusResponse(
            total_memories=total_memories,
            unconsolidated=unconsolidated,
            consolidations=consolidations,
            total_runs=total_runs,
        )

    def _row_to_memory(self, row: sqlite3.Row) -> HistoricalCaseMemoryRecord:
        return HistoricalCaseMemoryRecord(
            id=row["id"],
            title=row["title"],
            source=row["source"],
            raw_text=row["raw_text"],
            summary=row["summary"],
            pattern_hint=row["pattern_hint"],
            products=json.loads(row["products"]),
            resource_types=json.loads(row["resource_types"]),
            symptoms=json.loads(row["symptoms"]),
            error_codes=json.loads(row["error_codes"]),
            impact_scope=row["impact_scope"],
            trigger_conditions=json.loads(row["trigger_conditions"]),
            evidence=json.loads(row["evidence"]),
            preconditions=json.loads(row["preconditions"]),
            root_cause=row["root_cause"],
            verification_steps=json.loads(row["verification_steps"]),
            fix_actions=json.loads(row["fix_actions"]),
            signature=row["signature"],
            consolidated=bool(row["consolidated"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    def _row_to_pattern_consolidation(self, row: sqlite3.Row) -> PatternConsolidationRecord:
        return PatternConsolidationRecord(
            id=row["id"],
            title=row["title"],
            pattern=row["pattern"],
            summary=row["summary"],
            insight=row["insight"],
            source_ids=json.loads(row["source_ids"]),
            signals=json.loads(row["signals"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    def _row_to_run(self, row: sqlite3.Row) -> DiagnosisRunRecord:
        return DiagnosisRunRecord(
            id=row["id"],
            incident_title=row["incident_title"],
            incident_snapshot=json.loads(row["incident_snapshot"]),
            result=json.loads(row["result"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )
