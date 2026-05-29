"""Build the knowledge base, one (country, area) cell at a time.

Usage:
  ANTHROPIC_API_KEY=... python build_kb.py US GB FI TH      # Wave 1: 4 countries
  ANTHROPIC_API_KEY=... python build_kb.py --all            # All 80 countries
  ANTHROPIC_API_KEY=... python build_kb.py --resume         # Pick up where we left off

Already-completed cells are skipped, so the script is safely resumable.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
import time

from anthropic import APIStatusError

import kb_db
from areas import AREAS, AREAS_BY_KEY
from claude_client import RESEARCH_MODEL, research_country_area
from countries import CODE_TO_NAME, COUNTRIES


class CreditExhausted(Exception):
    """Account is out of credit; abort the whole run."""

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("build_kb")

CONCURRENCY = 1  # Tier 1 ITPM limit is 30k — sequential is the only safe choice


async def build_cell(country_code: str, area_key: str, sem: asyncio.Semaphore) -> dict:
    """Build a single cell; returns metadata for the run summary."""
    area = AREAS_BY_KEY[area_key]
    country_name = CODE_TO_NAME[country_code]
    label = f"{country_code}/{area_key:<16}"

    async with sem:
        if kb_db.has_cell(country_code, area_key):
            log.info("%s  · skipped (already in KB)", label)
            return {"label": label, "status": "skipped", "tokens_in": 0, "tokens_out": 0}

        t0 = time.monotonic()
        try:
            entry = await research_country_area(country_name, area)
        except APIStatusError as e:
            # Detect terminal billing failure and bail the whole run
            msg = str(getattr(e, "message", "")) or str(e)
            if "credit balance is too low" in msg.lower() or "credit balance" in msg.lower():
                raise CreditExhausted(msg) from e
            log.error("%s  · API error: %s", label, e)
            return {"label": label, "status": f"error: {e.status_code}", "tokens_in": 0, "tokens_out": 0}
        except Exception as e:  # noqa: BLE001
            log.exception("%s  · unhandled error", label)
            return {"label": label, "status": f"error: {e!r}", "tokens_in": 0, "tokens_out": 0}

        elapsed = time.monotonic() - t0
        kb_db.put_cell(country_code, area_key, entry.model_dump(), RESEARCH_MODEL)
        log.info(
            "%s  · done in %.1fs · norms=%d laws=%d gotchas=%d (locals_dont_know=%d)",
            label,
            elapsed,
            len(entry.norms),
            len(entry.laws),
            len(entry.gotchas),
            sum(1 for g in entry.gotchas if g.locals_dont_know),
        )
        return {"label": label, "status": "ok", "tokens_in": 0, "tokens_out": 0}


async def build(country_codes: list[str]) -> None:
    valid_codes = [c for c in country_codes if c in CODE_TO_NAME]
    invalid = [c for c in country_codes if c not in CODE_TO_NAME]
    for c in invalid:
        log.warning("ignoring unknown country code: %s", c)
    if not valid_codes:
        log.error("no valid country codes; aborting")
        sys.exit(1)

    tasks = [
        (code, area.key)
        for code in valid_codes
        for area in AREAS
    ]
    total = len(tasks)
    log.info(
        "building KB · %d countries · %d areas · %d cells · concurrency=%d · model=%s",
        len(valid_codes),
        len(AREAS),
        total,
        CONCURRENCY,
        RESEARCH_MODEL,
    )

    sem = asyncio.Semaphore(CONCURRENCY)
    started = time.monotonic()
    results: list[dict] = []
    bailed = False
    try:
        for c, a in tasks:
            result = await build_cell(c, a, sem)
            results.append(result)
    except CreditExhausted as e:
        log.error("CREDIT EXHAUSTED — aborting run. Top up at "
                  "https://console.anthropic.com/settings/billing then re-run "
                  "this script (resumable). Cause: %s", e)
        bailed = True
    elapsed = time.monotonic() - started

    ok = sum(1 for r in results if r["status"] == "ok")
    skipped = sum(1 for r in results if r["status"] == "skipped")
    errors = [r for r in results if r["status"].startswith("error")]

    log.info("--- run complete ---")
    log.info("ok      : %d", ok)
    log.info("skipped : %d (already in KB)", skipped)
    log.info("errors  : %d", len(errors))
    for r in errors[:10]:
        log.info("    %s — %s", r["label"], r["status"])
    log.info("elapsed : %.1fs", elapsed)
    log.info("KB size : %d cells", kb_db.count_cells())
    if bailed:
        log.info("RUN BAILED EARLY — credit exhausted. Top up + re-run with --all to resume.")
        sys.exit(2)


def parse_args() -> list[str]:
    p = argparse.ArgumentParser(description="Build the country×area knowledge base")
    p.add_argument(
        "countries",
        nargs="*",
        help="ISO country codes to build (e.g. US GB FI TH). Omit with --all for everything.",
    )
    p.add_argument("--all", action="store_true", help="Build every country in COUNTRIES")
    p.add_argument("--resume", action="store_true", help="Alias for --all; skips done cells")
    args = p.parse_args()

    if args.all or args.resume:
        return [code for code, _ in COUNTRIES]
    if args.countries:
        return [c.upper() for c in args.countries]
    p.error("provide country codes, --all, or --resume")
    return []


if __name__ == "__main__":
    asyncio.run(build(parse_args()))
