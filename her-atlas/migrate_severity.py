"""One-off: re-classify every law/gotcha in the existing KB to the new 5-tier severity scale.

OLD scale: red / orange / yellow
NEW scale: death / prison_long / prison_short / fine / faux_pas

For each cell we send the items + their old severity + the rule/penalty text to Claude
and ask for the new severity tag per item. The cell payload is updated in place.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
import sys
from typing import Literal

import anthropic
from pydantic import BaseModel, ConfigDict

from kb_db import DB_PATH

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("migrate")

NEW_SEV = Literal["death", "prison_long", "prison_short", "fine", "faux_pas"]


class SeverityList(BaseModel):
    model_config = ConfigDict(extra="forbid")
    severities: list[NEW_SEV]


SYSTEM_PROMPT = """You re-classify travel-law items into a new 5-tier severity scale.

OLD scale was 3 tiers: red / orange / yellow.
NEW scale is 5 tiers, ordered most-to-least serious:
- death        : death penalty is a real possibility under that jurisdiction's actual sentencing practice (drug trafficking in Thailand/Singapore/Malaysia/Vietnam/Iran/China; apostasy/blasphemy in Saudi Arabia/Iran).
- prison_long  : 5+ years imprisonment realistic (lèse-majesté, serious drug offences below trafficking thresholds, treason-adjacent, large-scale fraud).
- prison_short : under 5 years imprisonment realistic (drug possession, public order, lower-level offences, unlicensed driving).
- fine         : fines, deportation, denied entry, confiscation, civil penalties only — no realistic imprisonment.
- faux_pas     : no legal consequence; just social friction or causing offence.

Use the WORST realistic penalty under that jurisdiction's actual sentencing practice for tourists (not the theoretical statutory maximum). The user gives you N items, each on its own line. Return a JSON object with `severities`: a list of N new severity tags, in the same order. No explanation."""


def collect_items(payload: dict) -> list[tuple[str, str, str]]:
    """Returns a flat list of (kind, text_for_classification, current_severity)."""
    items = []
    for law in payload.get("laws", []):
        text = f"LAW · {law.get('rule', '')} | penalty: {law.get('penalty', '')}"
        items.append(("law", text, law.get("severity", "")))
    for g in payload.get("gotchas", []):
        text = f"GOTCHA · {g.get('title', '')} | {g.get('description', '')}"
        items.append(("gotcha", text, g.get("severity", "")))
    return items


def apply_new_severities(payload: dict, new_sevs: list[str]) -> dict:
    i = 0
    for law in payload.get("laws", []):
        law["severity"] = new_sevs[i]
        i += 1
    for g in payload.get("gotchas", []):
        g["severity"] = new_sevs[i]
        i += 1
    return payload


async def reclassify_cell(
    client: anthropic.AsyncAnthropic,
    country_code: str,
    area_key: str,
    payload: dict,
) -> dict:
    items = collect_items(payload)
    if not items:
        return payload

    item_block = "\n".join(
        f"{i+1}. (was {old or '?'}) {text}" for i, (_, text, old) in enumerate(items)
    )
    user_text = (
        f"COUNTRY={country_code}  AREA={area_key}\n\n"
        f"Reclassify the following {len(items)} items:\n\n{item_block}\n\n"
        "Return SeverityList.severities as a list of exactly "
        f"{len(items)} new severity tags, in the same order."
    )

    response = await client.messages.parse(
        model="claude-sonnet-4-6",
        max_tokens=1500,
        system=[
            {"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}
        ],
        messages=[{"role": "user", "content": user_text}],
        output_format=SeverityList,
    )

    if response.parsed_output is None:
        raise RuntimeError(
            f"reclassify {country_code}/{area_key} failed; stop_reason={response.stop_reason}"
        )

    new_sevs = response.parsed_output.severities
    if len(new_sevs) != len(items):
        raise RuntimeError(
            f"{country_code}/{area_key}: expected {len(items)} severities, got {len(new_sevs)}"
        )

    return apply_new_severities(payload, list(new_sevs))


async def main() -> int:
    client = anthropic.AsyncAnthropic(max_retries=6)

    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT country_code, area_key, payload FROM knowledge ORDER BY country_code, area_key"
    ).fetchall()
    log.info("found %d cells to migrate", len(rows))

    fixed, skipped, failed = 0, 0, 0
    for country_code, area_key, payload_text in rows:
        payload = json.loads(payload_text)
        items = collect_items(payload)
        already_new = all(
            it[2] in ("death", "prison_long", "prison_short", "fine", "faux_pas")
            for it in items
        )
        if items and already_new:
            log.info("%s/%-15s · already new scale, skipping", country_code, area_key)
            skipped += 1
            continue
        if not items:
            log.info("%s/%-15s · no items, skipping", country_code, area_key)
            skipped += 1
            continue

        try:
            new_payload = await reclassify_cell(client, country_code, area_key, payload)
        except Exception as e:  # noqa: BLE001
            log.exception("%s/%s failed: %s", country_code, area_key, e)
            failed += 1
            continue

        conn.execute(
            "UPDATE knowledge SET payload = ? WHERE country_code = ? AND area_key = ?",
            (json.dumps(new_payload, ensure_ascii=False), country_code, area_key),
        )
        conn.commit()
        log.info("%s/%-15s · migrated (%d items)", country_code, area_key, len(items))
        fixed += 1

    log.info("--- done ---  fixed=%d  skipped=%d  failed=%d", fixed, skipped, failed)
    conn.close()
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
