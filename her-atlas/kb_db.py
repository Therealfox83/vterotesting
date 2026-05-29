"""SQLite-backed knowledge base storage.

Keyed on (country_code, area_key). Each cell stores the full KnowledgeEntry JSON
plus build metadata. Separate file from briefings cache so the KB is durable.
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "knowledge.sqlite"


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS knowledge (
            country_code      TEXT NOT NULL,
            area_key          TEXT NOT NULL,
            payload           TEXT NOT NULL,
            model_used        TEXT NOT NULL,
            generated_at      INTEGER NOT NULL,
            manually_verified INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (country_code, area_key)
        )
        """
    )
    return conn


def has_cell(country_code: str, area_key: str) -> bool:
    with _connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM knowledge WHERE country_code = ? AND area_key = ?",
            (country_code, area_key),
        ).fetchone()
    return row is not None


def get_cell(country_code: str, area_key: str) -> dict | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT payload, generated_at, model_used FROM knowledge "
            "WHERE country_code = ? AND area_key = ?",
            (country_code, area_key),
        ).fetchone()
    if row is None:
        return None
    payload, generated_at, model_used = row
    return {
        "entry": json.loads(payload),
        "generated_at": generated_at,
        "model_used": model_used,
    }


def get_country_dossier(country_code: str) -> dict[str, dict] | None:
    """Return {area_key: entry} for the country across the 8 core areas, or None
    if any are missing. Used by the legacy differential briefing path."""
    from areas import AREAS

    with _connect() as conn:
        rows = conn.execute(
            "SELECT area_key, payload FROM knowledge WHERE country_code = ?",
            (country_code,),
        ).fetchall()

    by_area = {area_key: json.loads(payload) for area_key, payload in rows}
    missing = [a.key for a in AREAS if a.key not in by_area]
    if missing:
        return None
    return by_area


def get_full_dossier(country_code: str) -> dict[str, dict]:
    """Return {area_key: entry} for whatever cells exist — no completeness check.
    Used as input to the country-briefing generator."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT area_key, payload FROM knowledge WHERE country_code = ?",
            (country_code,),
        ).fetchall()
    return {area_key: json.loads(payload) for area_key, payload in rows}


def missing_cells_for(country_code: str) -> list[str]:
    """Missing cells across the 8 core areas only."""
    from areas import AREAS

    with _connect() as conn:
        rows = conn.execute(
            "SELECT area_key FROM knowledge WHERE country_code = ?",
            (country_code,),
        ).fetchall()
    present = {r[0] for r in rows}
    return [a.key for a in AREAS if a.key not in present]


def missing_cells_for_women_mode(country_code: str) -> list[str]:
    """Missing cells across the full 12 areas (8 core + 4 women)."""
    from areas import AREAS, WOMEN_AREAS

    with _connect() as conn:
        rows = conn.execute(
            "SELECT area_key FROM knowledge WHERE country_code = ?",
            (country_code,),
        ).fetchall()
    present = {r[0] for r in rows}
    return [a.key for a in AREAS + WOMEN_AREAS if a.key not in present]


def is_women_ready(country_code: str) -> bool:
    return not missing_cells_for_women_mode(country_code)


def put_cell(country_code: str, area_key: str, entry: dict, model_used: str) -> None:
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO knowledge (country_code, area_key, payload, model_used, generated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(country_code, area_key) DO UPDATE SET
                payload      = excluded.payload,
                model_used   = excluded.model_used,
                generated_at = excluded.generated_at
            """,
            (
                country_code,
                area_key,
                json.dumps(entry, ensure_ascii=False),
                model_used,
                int(time.time()),
            ),
        )


def count_cells() -> int:
    with _connect() as conn:
        return conn.execute("SELECT COUNT(*) FROM knowledge").fetchone()[0]


def coverage_by_country() -> dict[str, int]:
    """Returns {country_code: number_of_areas_present}."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT country_code, COUNT(*) FROM knowledge GROUP BY country_code"
        ).fetchall()
    return dict(rows)


def latest_update_for(country_code: str) -> int:
    """Most-recent generated_at across the country's cells (0 if none)."""
    with _connect() as conn:
        row = conn.execute(
            "SELECT MAX(generated_at) FROM knowledge WHERE country_code = ?",
            (country_code,),
        ).fetchone()
    return int(row[0] or 0)
