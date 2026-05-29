"""SQLite cache for generated briefings, keyed on (origin, destination)."""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "cache.sqlite"
DEFAULT_TTL_SECONDS = 30 * 24 * 60 * 60  # 30 days


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


def _init_db() -> None:
    """Create tables once at import and switch the file to WAL journalling — far better
    read/write concurrency with the offline precache writer than the default rollback
    journal. WAL is a persistent per-file setting, so doing it once here is enough."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS briefings (
                origin       TEXT NOT NULL,
                destination  TEXT NOT NULL,
                generated_at INTEGER NOT NULL,
                payload      TEXT NOT NULL,
                PRIMARY KEY (origin, destination)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS country_briefings (
                country      TEXT PRIMARY KEY,
                generated_at INTEGER NOT NULL,
                payload      TEXT NOT NULL
            )
            """
        )


_init_db()


def get_cached(origin: str, destination: str, ttl_seconds: int = DEFAULT_TTL_SECONDS) -> dict | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT generated_at, payload FROM briefings WHERE origin = ? AND destination = ?",
            (origin, destination),
        ).fetchone()
    if row is None:
        return None
    generated_at, payload = row
    if time.time() - generated_at > ttl_seconds:
        return None
    return {"generated_at": generated_at, "briefing": json.loads(payload)}


def put(origin: str, destination: str, briefing: dict) -> int:
    now = int(time.time())
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO briefings (origin, destination, generated_at, payload)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(origin, destination) DO UPDATE SET
                generated_at = excluded.generated_at,
                payload      = excluded.payload
            """,
            (origin, destination, now, json.dumps(briefing)),
        )
    return now


def invalidate(origin: str, destination: str) -> None:
    with _connect() as conn:
        conn.execute(
            "DELETE FROM briefings WHERE origin = ? AND destination = ?",
            (origin, destination),
        )


def get_cached_country(country: str, ttl_seconds: int = DEFAULT_TTL_SECONDS) -> dict | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT generated_at, payload FROM country_briefings WHERE country = ?",
            (country,),
        ).fetchone()
    if row is None:
        return None
    generated_at, payload = row
    if time.time() - generated_at > ttl_seconds:
        return None
    return {"generated_at": generated_at, "briefing": json.loads(payload)}


def put_country(country: str, briefing: dict) -> int:
    now = int(time.time())
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO country_briefings (country, generated_at, payload)
            VALUES (?, ?, ?)
            ON CONFLICT(country) DO UPDATE SET
                generated_at = excluded.generated_at,
                payload      = excluded.payload
            """,
            (country, now, json.dumps(briefing)),
        )
    return now


def invalidate_country(country: str) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM country_briefings WHERE country = ?", (country,))


def list_cached_countries(ttl_seconds: int = DEFAULT_TTL_SECONDS) -> list[str]:
    """Countries whose briefing is still within the TTL — i.e. does NOT need refreshing.
    Use this as a 'freshness' signal for precache, NOT for the public display list."""
    cutoff = int(time.time()) - ttl_seconds
    with _connect() as conn:
        rows = conn.execute(
            "SELECT country FROM country_briefings WHERE generated_at >= ?",
            (cutoff,),
        ).fetchall()
    return [r[0] for r in rows]


def list_cached_countries_all() -> list[str]:
    """Every country with a briefing, ignoring TTL. This is the PUBLIC display list, so a
    country never silently disappears from the site just because it aged past 30 days —
    stale content is far better than an empty dropdown. TTL is only a refresh hint above."""
    with _connect() as conn:
        rows = conn.execute("SELECT country FROM country_briefings").fetchall()
    return [r[0] for r in rows]


def country_generated_at(country: str) -> int | None:
    """The generated_at timestamp for a country's briefing, or None if absent (no TTL)."""
    with _connect() as conn:
        row = conn.execute(
            "SELECT generated_at FROM country_briefings WHERE country = ?", (country,)
        ).fetchone()
    return row[0] if row else None


def get_country_payload(country: str) -> dict | None:
    """Cached briefing for a country ignoring TTL: {generated_at, briefing}. For display/SSR."""
    with _connect() as conn:
        row = conn.execute(
            "SELECT generated_at, payload FROM country_briefings WHERE country = ?", (country,)
        ).fetchone()
    if row is None:
        return None
    return {"generated_at": row[0], "briefing": json.loads(row[1])}
