"""SQLite database layer for AEGIS."""

import sqlite3
import json
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any
import time


SCHEMA = """
CREATE TABLE IF NOT EXISTS investigations (
    case_id TEXT PRIMARY KEY,
    source_type TEXT NOT NULL,
    source_ref TEXT,
    issue_title TEXT,
    issue_description TEXT,
    issue_state TEXT,
    issue_labels TEXT,
    issue_author TEXT,
    issue_created_at TEXT,
    issue_comments TEXT,
    triage_output TEXT,
    investigation_output TEXT,
    router_output TEXT,
    action_output TEXT,
    proposed_action TEXT,
    approval_status TEXT DEFAULT 'PENDING',
    approval_comment TEXT,
    approval_timestamp TEXT,
    execution_status TEXT DEFAULT 'NOT_EXECUTED',
    execution_timestamp TEXT,
    final_report TEXT,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_investigations_created ON investigations(created_at);
CREATE INDEX IF NOT EXISTS idx_investigations_status ON investigations(approval_status);
"""


class Database:
    """SQLite database manager."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._init_db()

    def _init_db(self) -> None:
        """Initialize database schema."""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def _conn(self):
        """Get a database connection with row factory."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _generate_case_id(self) -> str:
        """Generate a unique case ID with timestamp and random component."""
        return f"case-{int(time.time() * 1000)}-{uuid.uuid4().hex[:8]}"

    def create_investigation(self, data: dict[str, Any]) -> str:
        """Create a new investigation record. Returns case_id."""
        case_id = data.get("case_id") or self._generate_case_id()
        now = time.time()
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO investigations (
                    case_id, source_type, source_ref, issue_title, issue_description,
                    issue_state, issue_labels, issue_author, issue_created_at, issue_comments,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    case_id,
                    data.get("source_type", "manual"),
                    data.get("source_ref"),
                    data.get("issue_title"),
                    data.get("issue_description"),
                    data.get("issue_state"),
                    json.dumps(data.get("issue_labels", [])),
                    data.get("issue_author"),
                    data.get("issue_created_at"),
                    json.dumps(data.get("issue_comments", [])),
                    now,
                    now,
                ),
            )
        return case_id

    def update_investigation(self, case_id: str, updates: dict[str, Any]) -> None:
        """Update an investigation record."""
        allowed_fields = {
            "triage_output", "investigation_output", "router_output", "action_output",
            "proposed_action", "approval_status", "approval_comment", "approval_timestamp",
            "execution_status", "execution_timestamp", "final_report"
        }
        set_clauses = []
        values = []
        for key, value in updates.items():
            if key in allowed_fields:
                set_clauses.append(f"{key} = ?")
                if isinstance(value, (dict, list)):
                    import json
                    values.append(json.dumps(value))
                else:
                    values.append(value)
        if not set_clauses:
            return
        set_clauses.append("updated_at = ?")
        values.append(time.time())
        values.append(case_id)
        with self._conn() as conn:
            conn.execute(f"UPDATE investigations SET {', '.join(set_clauses)} WHERE case_id = ?", values)

    def get_investigation(self, case_id: str) -> dict[str, Any] | None:
        """Get an investigation by case_id."""
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM investigations WHERE case_id = ?", (case_id,)).fetchone()
        if not row:
            return None
        return self._row_to_dict(row)

    def list_investigations(self, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
        """List investigations ordered by creation time."""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM investigations ORDER BY created_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def _row_to_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        """Convert sqlite3.Row to dict with parsed JSON fields."""
        d = dict(row)
        for field in ["issue_labels", "issue_comments", "triage_output", "investigation_output",
                      "router_output", "action_output", "proposed_action", "final_report"]:
            if d.get(field):
                try:
                    d[field] = json.loads(d[field])
                except (json.JSONDecodeError, TypeError):
                    pass
        return d


# Module-level singleton
_db_instance: Database | None = None


def get_database(db_path: str | None = None) -> Database:
    """Get or create the database singleton."""
    global _db_instance
    if _db_instance is None:
        _db_instance = Database(db_path or "aegis.db")
    return _db_instance


def reset_database(db_path: str = "aegis.db") -> None:
    """Reset the database singleton (for testing)."""
    global _db_instance
    _db_instance = None
    Path(db_path).unlink(missing_ok=True)
    _db_instance = Database(db_path)