"""Pre-build the entire KB + every (origin, destination) briefing so production
traffic hits zero Claude API calls (until cache TTL expires).

Two phases, sequential within and between:
  1. KB cells — 50 countries × 8 areas = 400 cells (skips already-done).
  2. Briefings — 50 × 49 = 2,450 ordered country pairs (skips already-cached).

Resumable: re-running picks up where it left off.

Usage:
  python precache_all.py                # both phases
  python precache_all.py --kb-only      # phase 1 only
  python precache_all.py --briefings-only  # phase 2 only (KB must already be ready)
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import time

from anthropic import APIStatusError

import db
import kb_db
from areas import AREAS, AREAS_BY_KEY
from claude_client import (
    DIFFERENTIAL_MODEL,
    RESEARCH_MODEL,
    generate_differential,
    research_country_area,
)
from countries import CODE_TO_NAME, COUNTRIES

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("precache")


class CreditExhausted(Exception):
    pass


def _is_credit_error(e: Exception) -> bool:
    msg = (str(getattr(e, "message", "")) or str(e)).lower()
    return "credit balance" in msg


async def build_kb_cell(code: str, area_key: str) -> str:
    if kb_db.has_cell(code, area_key):
        return "skipped"
    area = AREAS_BY_KEY[area_key]
    try:
        entry = await research_country_area(CODE_TO_NAME[code], area)
    except APIStatusError as e:
        if _is_credit_error(e):
            raise CreditExhausted(str(e)) from e
        return f"error: {e.status_code}"
    except Exception as e:  # noqa: BLE001
        if _is_credit_error(e):
            raise CreditExhausted(str(e)) from e
        return f"error: {e!r}"
    kb_db.put_cell(code, area_key, entry.model_dump(), RESEARCH_MODEL)
    return "ok"


async def build_briefing(origin: str, dest: str) -> str:
    origin_dossier = kb_db.get_country_dossier(origin)
    dest_dossier = kb_db.get_country_dossier(dest)
    if origin_dossier is None or dest_dossier is None:
        return "skipped:dossier-missing"

    kb_latest = max(
        kb_db.latest_update_for(origin),
        kb_db.latest_update_for(dest),
    )
    cached = db.get_cached(origin, dest)
    if cached is not None and cached["generated_at"] >= kb_latest:
        return "skipped"

    try:
        result = await generate_differential(
            CODE_TO_NAME[origin],
            CODE_TO_NAME[dest],
            origin_dossier,
            dest_dossier,
        )
    except APIStatusError as e:
        if _is_credit_error(e):
            raise CreditExhausted(str(e)) from e
        return f"error: {e.status_code}"
    except Exception as e:  # noqa: BLE001
        if _is_credit_error(e):
            raise CreditExhausted(str(e)) from e
        return f"error: {e!r}"
    db.put(origin, dest, result.model_dump())
    return "ok"


async def run_kb_phase() -> None:
    tasks = [(code, area.key) for code, _ in COUNTRIES for area in AREAS]
    total = len(tasks)
    log.info("=== KB phase: %d cells (model=%s) ===", total, RESEARCH_MODEL)
    ok = skipped = errors = 0
    for i, (code, akey) in enumerate(tasks, 1):
        t0 = time.monotonic()
        status = await build_kb_cell(code, akey)
        dur = time.monotonic() - t0
        log.info("[KB %4d/%d] %s/%-16s %s (%.1fs)", i, total, code, akey, status, dur)
        if status == "ok":
            ok += 1
        elif status == "skipped":
            skipped += 1
        else:
            errors += 1
    log.info("KB phase done: ok=%d skipped=%d errors=%d", ok, skipped, errors)


async def run_briefings_phase() -> None:
    pairs = [(o, d) for o, _ in COUNTRIES for d, _ in COUNTRIES if o != d]
    total = len(pairs)
    log.info("=== Briefings phase: %d pairs (model=%s) ===", total, DIFFERENTIAL_MODEL)
    ok = skipped = errors = 0
    for i, (o, d) in enumerate(pairs, 1):
        t0 = time.monotonic()
        status = await build_briefing(o, d)
        dur = time.monotonic() - t0
        log.info("[BR %4d/%d] %s->%s %s (%.1fs)", i, total, o, d, status, dur)
        if status == "ok":
            ok += 1
        elif status.startswith("skipped"):
            skipped += 1
        else:
            errors += 1
    log.info("Briefings phase done: ok=%d skipped=%d errors=%d", ok, skipped, errors)


async def main(kb: bool, briefings: bool) -> None:
    started = time.monotonic()
    try:
        if kb:
            await run_kb_phase()
        if briefings:
            await run_briefings_phase()
    except CreditExhausted as e:
        log.error("CREDIT EXHAUSTED — top up then re-run (resumable). Cause: %s", e)
        raise SystemExit(2)
    log.info("ALL DONE in %.1fs", time.monotonic() - started)


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--kb-only", action="store_true")
    p.add_argument("--briefings-only", action="store_true")
    args = p.parse_args()
    if args.kb_only and args.briefings_only:
        p.error("--kb-only and --briefings-only are mutually exclusive")
    return args


if __name__ == "__main__":
    args = parse_args()
    kb = not args.briefings_only
    briefings = not args.kb_only
    asyncio.run(main(kb=kb, briefings=briefings))
