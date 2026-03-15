from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from memory_agent.config import settings
from memory_agent.models import ConsolidationCreate, ConsolidationRecord, MemoryCreate, MemoryRecord, StatusResponse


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
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL DEFAULT '',
                    raw_text TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    entities TEXT NOT NULL DEFAULT '[]',
                    topics TEXT NOT NULL DEFAULT '[]',
                    connections TEXT NOT NULL DEFAULT '[]',
                    importance REAL NOT NULL DEFAULT 0.5,
                    content_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    consolidated INTEGER NOT NULL DEFAULT 0
                );
                CREATE UNIQUE INDEX IF NOT EXISTS idx_memories_content_hash
                ON memories(content_hash);

                CREATE TABLE IF NOT EXISTS consolidations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_ids TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    insight TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS processed_files (
                    path TEXT PRIMARY KEY,
                    content_hash TEXT NOT NULL,
                    processed_at TEXT NOT NULL
                );
                """
            )

    def create_memory(self, payload: MemoryCreate) -> MemoryRecord:
        created_at = utc_now()
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO memories (
                    source, raw_text, summary, entities, topics,
                    connections, importance, content_hash, created_at, consolidated
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    payload.source,
                    payload.raw_text,
                    payload.summary,
                    json.dumps(payload.entities, ensure_ascii=False),
                    json.dumps(payload.topics, ensure_ascii=False),
                    "[]",
                    payload.importance,
                    payload.content_hash,
                    created_at,
                ),
            )
            memory_id = cursor.lastrowid
        return self.get_memory(memory_id)

    def get_memory(self, memory_id: int) -> MemoryRecord:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
        if row is None:
            raise KeyError(f"memory {memory_id} not found")
        return self._row_to_memory(row)

    def memory_exists_by_hash(self, content_hash: str) -> Optional[MemoryRecord]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM memories WHERE content_hash = ?", (content_hash,)).fetchone()
        return self._row_to_memory(row) if row else None

    def list_memories(self, limit: int = 100) -> list[MemoryRecord]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM memories ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._row_to_memory(row) for row in rows]

    def list_unconsolidated(self, limit: Optional[int] = None) -> list[MemoryRecord]:
        actual_limit = limit or settings.max_consolidation_batch
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM memories
                WHERE consolidated = 0
                ORDER BY created_at ASC
                LIMIT ?
                """,
                (actual_limit,),
            ).fetchall()
        return [self._row_to_memory(row) for row in rows]

    def create_consolidation(self, payload: ConsolidationCreate) -> ConsolidationRecord:
        created_at = utc_now()
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO consolidations (source_ids, summary, insight, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    json.dumps(payload.source_ids, ensure_ascii=False),
                    payload.summary,
                    payload.insight,
                    created_at,
                ),
            )
            consolidation_id = cursor.lastrowid
            for connection in payload.connections:
                self._append_connection(conn, connection)
            placeholders = ",".join("?" for _ in payload.source_ids)
            conn.execute(
                f"UPDATE memories SET consolidated = 1 WHERE id IN ({placeholders})",
                payload.source_ids,
            )
        return self.get_consolidation(consolidation_id)

    def get_consolidation(self, consolidation_id: int) -> ConsolidationRecord:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM consolidations WHERE id = ?",
                (consolidation_id,),
            ).fetchone()
        if row is None:
            raise KeyError(f"consolidation {consolidation_id} not found")
        return self._row_to_consolidation(row)

    def list_consolidations(self, limit: int = 30) -> list[ConsolidationRecord]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM consolidations ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._row_to_consolidation(row) for row in rows]

    def delete_memory(self, memory_id: int) -> bool:
        with self.connect() as conn:
            cursor = conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
        return cursor.rowcount > 0

    def clear(self) -> dict:
        with self.connect() as conn:
            memories_deleted = conn.execute("SELECT COUNT(*) AS c FROM memories").fetchone()["c"]
            conn.execute("DELETE FROM memories")
            conn.execute("DELETE FROM consolidations")
            conn.execute("DELETE FROM processed_files")
        return {"status": "cleared", "memories_deleted": memories_deleted}

    def mark_file_processed(self, path: Path, content_hash: str) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO processed_files (path, content_hash, processed_at)
                VALUES (?, ?, ?)
                """,
                (str(path), content_hash, utc_now()),
            )

    def is_file_processed(self, path: Path, content_hash: str) -> bool:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM processed_files WHERE path = ? AND content_hash = ?",
                (str(path), content_hash),
            ).fetchone()
        return row is not None

    def status(self) -> StatusResponse:
        with self.connect() as conn:
            total_memories = conn.execute("SELECT COUNT(*) AS c FROM memories").fetchone()["c"]
            unconsolidated = conn.execute(
                "SELECT COUNT(*) AS c FROM memories WHERE consolidated = 0"
            ).fetchone()["c"]
            consolidations = conn.execute("SELECT COUNT(*) AS c FROM consolidations").fetchone()["c"]
            processed_files = conn.execute("SELECT COUNT(*) AS c FROM processed_files").fetchone()["c"]
        return StatusResponse(
            total_memories=total_memories,
            unconsolidated=unconsolidated,
            consolidations=consolidations,
            processed_files=processed_files,
        )

    def _append_connection(self, conn: sqlite3.Connection, connection: dict) -> None:
        from_id = connection.get("from_id")
        to_id = connection.get("to_id")
        relationship = connection.get("relationship", "")
        if not from_id or not to_id:
            return
        for current_id, linked_id in ((from_id, to_id), (to_id, from_id)):
            row = conn.execute(
                "SELECT connections FROM memories WHERE id = ?",
                (current_id,),
            ).fetchone()
            if row is None:
                continue
            existing = json.loads(row["connections"])
            item = {"linked_to": linked_id, "relationship": relationship}
            if item not in existing:
                existing.append(item)
                conn.execute(
                    "UPDATE memories SET connections = ? WHERE id = ?",
                    (json.dumps(existing, ensure_ascii=False), current_id),
                )

    def _row_to_memory(self, row: sqlite3.Row) -> MemoryRecord:
        return MemoryRecord(
            id=row["id"],
            source=row["source"],
            raw_text=row["raw_text"],
            summary=row["summary"],
            entities=json.loads(row["entities"]),
            topics=json.loads(row["topics"]),
            importance=row["importance"],
            content_hash=row["content_hash"],
            connections=json.loads(row["connections"]),
            consolidated=bool(row["consolidated"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    def _row_to_consolidation(self, row: sqlite3.Row) -> ConsolidationRecord:
        return ConsolidationRecord(
            id=row["id"],
            source_ids=json.loads(row["source_ids"]),
            summary=row["summary"],
            insight=row["insight"],
            created_at=datetime.fromisoformat(row["created_at"]),
        )
