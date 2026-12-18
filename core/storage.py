"""Swappable ATS & job-board cache adapter.

Default mode uses a zero-config SQLite file on disk (ideal for local Option 1
and single-instance hosted deployments on Fly.io / Render). Swapping in Postgres
or Redis later only requires implementing the same 4 methods on this interface.
"""

from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List, Optional


DEFAULT_TTL_SECONDS = int(os.getenv("WARMPATH_CACHE_TTL_SECONDS", str(12 * 3600)))


class LocalSQLiteCache:
    def __init__(self, db_path: Optional[str] = None) -> None:
        default_path = Path(__file__).resolve().parent.parent / "data" / "warmpath_cache.db"
        self.db_path = Path(db_path or os.getenv("WARMPATH_DB_PATH", str(default_path)))
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS company_ats_cache (
                    company_key TEXT PRIMARY KEY,
                    company_name TEXT NOT NULL,
                    ats_type TEXT,
                    board_slug TEXT,
                    board_url TEXT,
                    status TEXT NOT NULL,
                    jobs_json TEXT NOT NULL,
                    fetched_at REAL NOT NULL
                )
                """
            )
            conn.commit()

    def get_company_jobs(
        self, company_key: str, ttl_seconds: int = DEFAULT_TTL_SECONDS
    ) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM company_ats_cache WHERE company_key = ?",
                (company_key,),
            ).fetchone()
        if not row:
            return None
        age = time.time() - float(row["fetched_at"])
        if age > ttl_seconds:
            return None
        try:
            jobs = json.loads(row["jobs_json"])
        except json.JSONDecodeError:
            return None
        return {
            "companyKey": row["company_key"],
            "companyName": row["company_name"],
            "atsType": row["ats_type"],
            "boardSlug": row["board_slug"],
            "boardUrl": row["board_url"],
            "status": row["status"],
            "jobs": jobs,
            "fetchedAt": row["fetched_at"],
            "cached": True,
        }

    def set_company_jobs(
        self,
        company_key: str,
        company_name: str,
        ats_type: Optional[str],
        board_slug: Optional[str],
        board_url: Optional[str],
        status: str,
        jobs: List[Dict[str, Any]],
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO company_ats_cache
                    (company_key, company_name, ats_type, board_slug, board_url, status, jobs_json, fetched_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(company_key) DO UPDATE SET
                    company_name = excluded.company_name,
                    ats_type = excluded.ats_type,
                    board_slug = excluded.board_slug,
                    board_url = excluded.board_url,
                    status = excluded.status,
                    jobs_json = excluded.jobs_json,
                    fetched_at = excluded.fetched_at
                """,
                (
                    company_key,
                    company_name,
                    ats_type,
                    board_slug,
                    board_url,
                    status,
                    json.dumps(jobs, ensure_ascii=False),
                    time.time(),
                ),
            )
            conn.commit()

    def stats(self) -> Dict[str, Any]:
        with self._connect() as conn:
            total = conn.execute("SELECT COUNT(*) FROM company_ats_cache").fetchone()[0]
            ok = conn.execute(
                "SELECT COUNT(*) FROM company_ats_cache WHERE status = 'ok'"
            ).fetchone()[0]
        return {"cachedCompanies": total, "supportedBoardsCached": ok, "backend": "sqlite"}


def create_cache() -> LocalSQLiteCache:
    """Factory that can switch on STORAGE_MODE in future cloud deployments."""
    return LocalSQLiteCache()
