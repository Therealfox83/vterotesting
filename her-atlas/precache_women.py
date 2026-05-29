"""Precache the women's-mode extension: fill the 4 women KB areas for each
country, then generate the country briefing once all 12 areas are present.

Interleaved per country (women cells → briefing) so each country either lands
fully briefed or doesn't show up at all. Resumable: skips already-filled cells
and already-cached briefings. Exits cleanly on credit exhaustion so the user
can top up and rerun.

Usage:
  .venv/bin/python precache_women.py
"""

from __future__ import annotations

import asyncio
import logging
import time

import db
import kb_db
from areas import AREAS, WOMEN_AREAS
from claude_client import (
    RESEARCH_MODEL,
    generate_country_briefing,
    research_country_area,
)
from countries import COUNTRIES

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("precache-women")


def _is_credit_error(e: BaseException) -> bool:
    msg = str(e).lower()
    return "credit balance" in msg or "credit_balance" in msg


class CreditExhausted(Exception):
    pass


async def _fill_country(code: str, name: str) -> None:
    """Fill any missing cells (core + women) for this country, then generate the
    briefing if the dossier is now complete and not already cached."""
    for area in AREAS + WOMEN_AREAS:
        if kb_db.has_cell(code, area.key):
            continue
        start = time.time()
        try:
            entry = await research_country_area(name, area)
        except Exception as e:  # noqa: BLE001
            if _is_credit_error(e):
                raise CreditExhausted from e
            log.exception("KB %s/%s failed — skipping cell", code, area.key)
            continue
        kb_db.put_cell(code, area.key, entry.model_dump(), RESEARCH_MODEL)
        log.info("KB %s/%s ok (%.1fs)", code, area.key, time.time() - start)

    if not kb_db.is_women_ready(code):
        missing = kb_db.missing_cells_for_women_mode(code)
        log.info("%s not yet women-ready (missing: %s) — briefing skipped", code, ",".join(missing))
        return

    if db.get_cached_country(code) is not None:
        return

    start = time.time()
    dossier = kb_db.get_full_dossier(code)
    try:
        briefing = await generate_country_briefing(name, dossier)
    except Exception as e:  # noqa: BLE001
        if _is_credit_error(e):
            raise CreditExhausted from e
        log.exception("BRIEF %s failed — skipping", code)
        return
    db.put_country(code, briefing.model_dump())
    log.info("BRIEF %s ok (%.1fs)", code, time.time() - start)


# Explicit user-specified priority list — processed in this exact order first.
# ES (Spain) pushed to the front 2026-05-28 per user request.
EXPLICIT_PRIORITY = [
    "ES", "TH", "CR", "JM", "MX", "BR", "AR", "ZA", "AU", "MY", "VN", "JP", "IN", "LK",
]
EXPLICIT_PRIORITY_INDEX = {code: i for i, code in enumerate(EXPLICIT_PRIORITY)}

# After the explicit list: continue with bucketed cultural-clash destinations.
BUCKET_1_FAR_EAST_ME_AFRICA = {
    "CN", "JP", "KR", "HK", "TH", "VN", "MY", "ID", "PH", "SG", "IN", "LK",
    "SA", "AE", "IL", "TR",
    "EG", "MA", "ZA",
}
BUCKET_2_CENTRAL_LATIN = {"AR", "BR", "CL", "CR", "CU", "DO", "JM", "MX", "PE"}
BUCKET_3_MEDITERRANEAN = {"GR", "ES", "IT", "PT"}  # added 2026-05-28 per user request
# Skipped (Anglo-Western / Northern European / low cultural-clash):
#   AT BE CA CH CZ DE DK FI FR GB HR HU IE NL NO PL RU SE US NZ
# (AU promoted into the explicit list; GR/ES/IT/PT promoted to bucket 3.)


def _bucket(code: str) -> int:
    if code in EXPLICIT_PRIORITY_INDEX:
        return 0  # explicit list goes first
    if code in BUCKET_1_FAR_EAST_ME_AFRICA:
        return 1
    if code in BUCKET_2_CENTRAL_LATIN:
        return 2
    if code in BUCKET_3_MEDITERRANEAN:
        return 3
    return 99  # skip


def _sort_key(code: str, coverage_count: int) -> tuple:
    """Sort key for budget efficiency: most-ready (cheapest to complete) FIRST,
    then bucket asc, then explicit-list index. With a fixed budget we want to
    lock in the cheap completions before the expensive full-builds."""
    return (-coverage_count, _bucket(code), EXPLICIT_PRIORITY_INDEX.get(code, 999), code)


async def main() -> None:
    coverage = kb_db.coverage_by_country()
    scoped = [(c, n) for c, n in COUNTRIES if _bucket(c) < 99]
    by_priority = sorted(scoped, key=lambda cn: _sort_key(cn[0], coverage.get(cn[0], 0)))

    log.info("=== Precache women's-mode extension over %d in-scope countries ===", len(by_priority))
    log.info("Explicit priority: %s", ", ".join(c for c, _ in by_priority if _bucket(c) == 0))
    log.info("Then Bucket 1 (Far East/ME/Africa): %s", ", ".join(c for c, _ in by_priority if _bucket(c) == 1))
    log.info("Then Bucket 2 (Central+Latin America): %s", ", ".join(c for c, _ in by_priority if _bucket(c) == 2))

    for i, (code, name) in enumerate(by_priority, 1):
        log.info(
            "[%d/%d] (B%d) %s — %s (%d/12 cells now)",
            i, len(by_priority), _bucket(code), code, name, coverage.get(code, 0),
        )
        try:
            await _fill_country(code, name)
        except CreditExhausted:
            log.error("CREDIT EXHAUSTED at %s — stopping. Top up and rerun.", code)
            return

    log.info("=== Done. ===")


if __name__ == "__main__":
    asyncio.run(main())
