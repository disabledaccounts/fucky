from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass
class Attempt:
    site_id: str
    giveaway_key: str
    email: str
    status: str
    message: str


def open_db(path: str = "entries.db") -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            site_id TEXT NOT NULL,
            giveaway_key TEXT NOT NULL,
            email TEXT NOT NULL,
            status TEXT NOT NULL,
            attempted_at TEXT NOT NULL,
            message TEXT,
            UNIQUE(giveaway_key, email)
        )
        """
    )
    conn.commit()
    return conn


def already_successful(conn: sqlite3.Connection, giveaway_key: str, email: str) -> bool:
    row = conn.execute(
        """SELECT 1 FROM entries
           WHERE giveaway_key = ? AND email = ? AND status = 'success'
           LIMIT 1""",
        (giveaway_key, email),
    ).fetchone()
    return row is not None


def save_attempt(conn: sqlite3.Connection, attempt: Attempt) -> None:
    conn.execute(
        """
        INSERT INTO entries(site_id, giveaway_key, email, status, attempted_at, message)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(giveaway_key, email) DO UPDATE SET
          site_id=excluded.site_id,
          status=excluded.status,
          attempted_at=excluded.attempted_at,
          message=excluded.message
        """,
        (
            attempt.site_id,
            attempt.giveaway_key,
            attempt.email,
            attempt.status,
            datetime.now(UTC).isoformat(),
            attempt.message,
        ),
    )
    conn.commit()
