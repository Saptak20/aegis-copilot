"""Cache manager for AEGIS with SQLite persistence."""

import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Optional


SCHEMA = """
CREATE TABLE IF NOT EXISTS cache_entries (
    cache_key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    etag TEXT,
    created_at REAL NOT NULL,
    expires_at REAL,
    access_count INTEGER DEFAULT 0,
    last_accessed_at REAL
);

CREATE INDEX IF NOT EXISTS idx_cache_expires ON cache_entries(expires_at);
CREATE INDEX IF NOT EXISTS idx_cache_created ON cache_entries(created_at);
"""


class CacheManager:
    """SQLite-backed cache manager with TTL and ETag support."""

    def __init__(self, db_path: Optional[str] = None, default_ttl: int = 3600) -> None:
        self._db_path = db_path or "aegis.db"
        self._default_ttl = default_ttl
        self._init_cache_table()

    def _init_cache_table(self) -> None:
        """Initialize the cache table in the database."""
        Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def _conn(self):
        """Get a database connection."""
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _generate_key(self, prefix: str, *parts: str) -> str:
        """Generate a consistent cache key."""
        return f"{prefix}:{':'.join(parts)}"

    def get(self, key: str) -> Optional[Any]:
        """Retrieve a cached value if fresh."""
        now = time.time()
        with self._conn() as conn:
            row = conn.execute(
                "SELECT value, expires_at FROM cache_entries WHERE cache_key = ?",
                (key,),
            ).fetchone()

            if not row:
                return None

            value_json, expires_at = row["value"], row["expires_at"]

            # Check expiration
            if expires_at is not None and expires_at < now:
                # Expired - delete and return miss
                conn.execute("DELETE FROM cache_entries WHERE cache_key = ?", (key,))
                return None

            # Update access stats
            conn.execute(
                "UPDATE cache_entries SET access_count = access_count + 1, last_accessed_at = ? WHERE cache_key = ?",
                (time.time(), key),
            )

            try:
                return json.loads(value_json)
            except json.JSONDecodeError:
                return None

    def set(
        self,
        key: str,
        value: Any,
        ttl: Optional[int] = None,
        etag: Optional[str] = None,
    ) -> None:
        """Store a value in cache with optional TTL and ETag."""
        now = time.time()
        ttl = ttl if ttl is not None else self._default_ttl
        expires_at = now + ttl if ttl > 0 else None

        value_json = json.dumps(value)

        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO cache_entries (cache_key, value, etag, created_at, expires_at, access_count, last_accessed_at)
                VALUES (?, ?, ?, ?, ?, 0, ?)
                ON CONFLICT(cache_key) DO UPDATE SET
                    value = excluded.value,
                    etag = excluded.etag,
                    expires_at = excluded.expires_at,
                    last_accessed_at = excluded.last_accessed_at
                """,
                (key, value_json, etag, now, expires_at, now),
            )

    def get_with_etag(self, key: str) -> tuple[Optional[Any], Optional[str]]:
        """Retrieve cached value and its ETag."""
        now = time.time()
        with self._conn() as conn:
            row = conn.execute(
                "SELECT value, etag, expires_at FROM cache_entries WHERE cache_key = ?",
                (key,),
            ).fetchone()

            if not row:
                return None, None

            value_json, etag, expires_at = row["value"], row["etag"], row["expires_at"]

            if expires_at is not None and expires_at < now:
                conn.execute("DELETE FROM cache_entries WHERE cache_key = ?", (key,))
                return None, None

            # Update access stats
            conn.execute(
                "UPDATE cache_entries SET access_count = access_count + 1, last_accessed_at = ? WHERE cache_key = ?",
                (time.time(), key),
            )

            try:
                return json.loads(value_json), etag
            except json.JSONDecodeError:
                return None, None

    def delete(self, key: str) -> bool:
        """Delete a cache entry. Returns True if deleted."""
        with self._conn() as conn:
            cursor = conn.execute("DELETE FROM cache_entries WHERE cache_key = ?", (key,))
            return cursor.rowcount > 0

    def clear_expired(self) -> int:
        """Remove all expired entries. Returns count of deleted entries."""
        now = time.time()
        with self._conn() as conn:
            cursor = conn.execute("DELETE FROM cache_entries WHERE expires_at IS NOT NULL AND expires_at < ?", (now,))
            return cursor.rowcount

    def clear_all(self) -> int:
        """Clear all cache entries. Returns count of deleted entries."""
        with self._conn() as conn:
            cursor = conn.execute("DELETE FROM cache_entries")
            return cursor.rowcount

    def get_stats(self) -> dict[str, Any]:
        """Get cache statistics."""
        now = time.time()
        with self._conn() as conn:
            total = conn.execute("SELECT COUNT(*) as count FROM cache_entries").fetchone()["count"]
            expired = conn.execute(
                "SELECT COUNT(*) as count FROM cache_entries WHERE expires_at IS NOT NULL AND expires_at < ?",
                (now,),
            ).fetchone()["count"]
            total_size = conn.execute(
                "SELECT SUM(LENGTH(value)) as size FROM cache_entries"
            ).fetchone()["size"] or 0

            return {
                "total_entries": total,
                "expired_entries": expired,
                "active_entries": total - expired,
                "total_size_bytes": total_size,
            }


# Convenience functions for common cache patterns
def cache_github_issue(owner: str, repo: str, issue_number: int) -> str:
    """Generate cache key for a GitHub issue."""
    return f"github:issue:{owner}:{repo}:{issue_number}"


def cache_github_comments(owner: str, repo: str, issue_number: int) -> str:
    """Generate cache key for GitHub issue comments."""
    return f"github:comments:{owner}:{repo}:{issue_number}"


def cache_gitlab_issue(project_id: str, issue_iid: int) -> str:
    """Generate cache key for a GitLab issue."""
    return f"gitlab:issue:{project_id}:{issue_iid}"


def cache_gitlab_comments(project_id: str, issue_iid: int) -> str:
    """Generate cache key for GitLab issue comments."""
    return f"gitlab:comments:{project_id}:{issue_iid}"