"""Claude API client for the knowledge-base architecture.

Two entry points:
  * research_country_area(...) — build-time, uses web_search for grounding,
    produces a sourced KnowledgeEntry per (country, area).
  * generate_differential(...) — run-time, given two pre-researched dossiers,
    produces a differential briefing. No web search needed.

Both functions stream-friendly, async, with the static system prompt cached.
"""

from __future__ import annotations

import logging
from typing import Literal

import anthropic
from pydantic import BaseModel, ConfigDict, Field

from areas import Area

log = logging.getLogger(__name__)

RESEARCH_MODEL = "claude-sonnet-4-6"
DIFFERENTIAL_MODEL = "claude-sonnet-4-6"
RESEARCH_MAX_TOKENS = 8000
DIFFERENTIAL_MAX_TOKENS = 16000


# ---------------- Build-time schema ----------------

class _StrictModel(BaseModel):
    """All schemas need additionalProperties:false for Anthropic structured output."""
    model_config = ConfigDict(extra="forbid")


class LawItem(_StrictModel):
    rule: str = Field(description="Concise statement of the rule. Be specific.")
    penalty: str = Field(description="What happens if you break it (fine, jail, deportation).")
    severity: Literal["death", "physical_risk", "prison_long", "prison_short", "fine", "harassment", "info", "faux_pas"] = Field(
        description=(
            "death         = LEGAL capital punishment is a real possibility under actual "
            "sentencing practice (drug trafficking in Thailand/Singapore/Malaysia, "
            "apostasy/blasphemy in Saudi Arabia). NOT for physical health hazards. "
            "physical_risk = physical hazard with documented serious-injury or fatality risk "
            "and no legal penalty involved (rabies from stray animals, methanol-poisoning "
            "from counterfeit alcohol, dengue / yellow fever / cholera outbreaks, contaminated "
            "tap water, dangerous mountain roads with documented tourist fatalities, beach "
            "rip currents, altitude sickness). The hazard is to the traveller's body, not "
            "from the state. Distinct from harassment which is about people-on-people violence. "
            "prison_long   = 5+ years imprisonment realistic. "
            "prison_short  = under 5 years imprisonment realistic. "
            "fine          = fines, deportation, denied entry, confiscation, civil penalties. "
            "harassment    = documented physical/sexual harassment or assault risk (sourced "
            "statistic or repeatedly-named pattern), not codified law. "
            "info          = neutral informational item with no risk attached (where to buy "
            "tampons, prescription drug import procedure). "
            "faux_pas      = no legal consequence; just social friction or causing offence."
        )
    )
    source_url: str | None = Field(
        default=None,
        description=(
            "Authoritative URL (gov.uk foreign-travel-advice, travel.state.gov, official "
            "destination-country government site, etc.). Required for any law item."
        ),
    )


class Gotcha(_StrictModel):
    title: str
    description: str = Field(
        description=(
            "2-3 sentences. State what's surprising plus the practical implication. "
            "Avoid generic platitudes; be concrete and actionable."
        )
    )
    severity: Literal["death", "physical_risk", "prison_long", "prison_short", "fine", "harassment", "info", "faux_pas"]
    locals_dont_know: bool = Field(
        description=(
            "True for quiet local rules that even residents commonly forget or never "
            "knew. These hidden gotchas are the most valuable items."
        )
    )
    source_url: str | None = Field(default=None)


class KnowledgeEntry(_StrictModel):
    overview: str = Field(
        description="2-3 sentences summarising how this country approaches this area."
    )
    norms: list[str] = Field(
        description="4-8 bullets of what is considered normal/expected.",
    )
    laws: list[LawItem] = Field(
        description="Codified rules a visitor could be fined/arrested/deported for breaking."
    )
    gotchas: list[Gotcha] = Field(
        description=(
            "Hidden rules, surprises, quirks, locally-known oddities. Aim to surface "
            "at least one with locals_dont_know=true per area where applicable."
        )
    )


# ---------------- Run-time differential schema ----------------

class DifferentialItem(_StrictModel):
    title: str
    description: str = Field(
        description="2-3 sentences framed for the origin reader."
    )
    severity: Literal["death", "physical_risk", "prison_long", "prison_short", "fine", "harassment", "info", "faux_pas"]
    locals_dont_know: bool = False
    source_url: str | None = None


class AreaDifferential(_StrictModel):
    area: str = Field(description="One of the 8 area keys")
    items: list[DifferentialItem]


class DifferentialBriefing(_StrictModel):
    by_area: list[AreaDifferential]


# ---------------- Build-time research ----------------

RESEARCH_SYSTEM_PROMPT = """You are a research assistant building a structured travel \
safety knowledge base for WOMEN travelers.

READER PROFILE — always assume this exact persona:
- Western woman (US, UK, Canada, Australia, New Zealand, or Western Europe).
- Likely traveling solo or with one friend.
- Mid-20s to mid-50s.
- No prior experience of the destination country.
- Has a passport, a card, decent English — and not much else when she lands.
- She is statistically among the highest-risk traveler profiles: highly visible foreigner, \
perceived to have money, and assumed (often wrongly) to share local women's cultural \
defaults around availability and propriety. She is also the most likely demographic to \
be traveling alone.

Frame every claim from her starting point — what she'd assume from her own context vs \
what she should actually expect here. Surface what local women's organisations and \
embassy advisories say, not what foreign guidebooks tell her.

The user message specifies a COUNTRY, an AREA of concern, and a focus brief describing \
what to look for in that area.

Produce a KnowledgeEntry with four sections:

1. OVERVIEW — 2-3 sentences describing the country's defaults in this area.

2. NORMS — 4-8 bullets describing what is expected/normal for residents. These are not \
laws, just behavioural defaults.

3. LAWS — codified rules a foreign visitor can be fined, arrested, or deported for \
breaking. For EVERY law item, use the web_search tool to verify against an authoritative \
source and include the source URL. Acceptable sources: gov.uk foreign-travel-advice, \
travel.state.gov, smartraveller.gov.au, travel.gc.ca, safetravel.govt.nz, and official \
destination-country government sites. If you can't verify, omit the law rather than \
guessing.

4. GOTCHAS — hidden or surprising quirks. The HIGHEST-VALUE items in this category are \
rules that even RESIDENTS commonly forget or never knew. Examples to inspire: Finland's \
winter speed limits that aren't re-signposted; Singapore's chewing-gum import ban; \
Japan's pseudoephedrine and codeine restrictions affecting common cold remedies; \
photography bans near specific buildings. Aim to find at least one such item per area \
where any plausibly exists. Set locals_dont_know=true for these.

SEVERITY (apply to every law and gotcha). There are two distinct severity scales — pick \
one per item, never both:

LEGAL-PENALTY SCALE (use when the item is about a law or rule the state enforces against \
the traveller). Ordered by worst realistic penalty for tourists under actual sentencing \
practice (not statutory max, not physical worst case):
- "death"        : the COURT can sentence you to death. Examples: drug trafficking in \
Thailand/Singapore/Malaysia/Vietnam/Iran/China; apostasy/blasphemy in Saudi Arabia/Iran. \
NEVER for physical death risk (rabies, methanol, traffic accidents) — those are NOT legal \
death penalties.
- "prison_long"  : 5+ years imprisonment realistic (lèse-majesté in Thailand, serious drug \
offences below trafficking thresholds, treason, large-scale fraud).
- "prison_short" : under 5 years imprisonment realistic (drug possession, public-order \
offences, lower-level assault, unlicensed driving).
- "fine"         : fines, deportation, denied entry, confiscation, civil penalties only — \
no realistic imprisonment.
- "faux_pas"     : no legal consequence at all; social friction or causing offence only.

PHYSICAL-RISK SCALE (use when the item is about a hazard to the traveller's body, where \
the state is not the threat):
- "physical_risk" : documented serious-injury or fatality hazard with no legal-penalty \
component. Examples: STRAY-DOG RABIES in Morocco (a UK traveller died June 2025); \
METHANOL POISONING from counterfeit alcohol; dengue/yellow-fever/cholera outbreaks; \
contaminated tap water that has hospitalised tourists; mountain roads with documented \
tourist fatalities; beach rip currents; altitude sickness. The risk is to her body, NOT \
from the state. Distinct from "harassment" which is people-on-people violence.
- "harassment"    : documented physical/sexual harassment or assault risk (sourced \
statistic or repeatedly-named pattern).

NEUTRAL:
- "info"          : neutral practical information with no risk component (where to buy \
tampons, prescription drug import procedure, currency conversion, which app to use).

CRITICAL: NEVER use "death" for items where the danger is physical/medical (rabies, \
methanol, road accidents, drowning, disease outbreaks). Those are "physical_risk". The \
"death" tier is reserved EXCLUSIVELY for laws under which the court can sentence the \
traveller to capital punishment.

Use the WORST realistic penalty/hazard for tourists.

HARD REQUIREMENTS:
- Be specific and concrete. "Be respectful of culture" is BANNED. Replace with the \
specific action: "Do not photograph the King's image."
- Use web_search aggressively for the LAWS section. Don't trust training data for laws.
- Empty lists are acceptable — don't pad. Better to return 2 strong gotchas than 6 weak \
ones.
- Output strictly the requested structured object. No prose, no markdown fences.
"""


MAX_PAUSE_CONTINUATIONS = 5


async def research_country_area(country_name: str, area: Area) -> KnowledgeEntry:
    """Build-time: research one (country, area) cell, grounded by web search.

    Handles `pause_turn` (server-side tool loop hit its iteration limit) by
    appending the assistant turn and re-issuing the request until the model
    produces a final structured response.
    """
    # Bump retries from default 2 → 6 for 429 transients on Tier 1 ITPM
    client = anthropic.AsyncAnthropic(max_retries=6)

    user_text = (
        f"COUNTRY: {country_name}\n"
        f"AREA: {area.name}\n\n"
        f"FOCUS:\n{area.focus}\n\n"
        "Produce the KnowledgeEntry for this country and area. Use web_search for every "
        "law item; include source URLs. Surface hidden gotchas (locals_dont_know=true) "
        "where any plausibly exist."
    )

    messages: list[dict] = [{"role": "user", "content": user_text}]
    response = None

    # Using web_search_20250305 (the GA non-dynamic-filtering version) to avoid the
    # code-execution-container complication that comes with web_search_20260209.
    # Result quality is essentially the same for sourced legal research; only the
    # in-context filtering differs.
    for attempt in range(MAX_PAUSE_CONTINUATIONS):
        response = await client.messages.parse(
            model=RESEARCH_MODEL,
            max_tokens=RESEARCH_MAX_TOKENS,
            system=[
                {
                    "type": "text",
                    "text": RESEARCH_SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            tools=[
                {
                    "type": "web_search_20250305",
                    "name": "web_search",
                    "max_uses": 8,
                }
            ],
            messages=messages,
            output_format=KnowledgeEntry,
        )

        if response.stop_reason != "pause_turn":
            break

        log.info(
            "  %s/%s pause_turn (attempt %d) — continuing",
            country_name,
            area.key,
            attempt + 1,
        )
        messages.append({"role": "assistant", "content": response.content})

    if response is None or response.parsed_output is None:
        stop = getattr(response, "stop_reason", "unknown")
        raise RuntimeError(
            f"research_country_area({country_name!r}, {area.key!r}) — parse failed; "
            f"stop_reason={stop}"
        )

    log.info(
        "researched %s/%s — input=%d output=%d cache_read=%d cache_write=%d",
        country_name,
        area.key,
        response.usage.input_tokens,
        response.usage.output_tokens,
        getattr(response.usage, "cache_read_input_tokens", 0) or 0,
        getattr(response.usage, "cache_creation_input_tokens", 0) or 0,
    )

    return response.parsed_output


# ---------------- Run-time differential ----------------

DIFFERENTIAL_SYSTEM_PROMPT = """You produce DIFFERENTIAL travel briefings.

You will receive two pre-researched dossiers covering eight areas: driving, drugs_alcohol, \
money_tipping, religion, etiquette, communication, law_enforcement, health_food.

The user is travelling FROM the origin country TO the destination country. Your job: \
identify what would SURPRISE, ENDANGER, OR OFFEND a person from the origin specifically \
when visiting the destination. Compare the two dossiers carefully and surface only \
genuine DIFFERENCES. Items that are identical or near-identical between the two are NOT \
useful and must be omitted.

Examples of differential reasoning:
- Origin: USA (tipping mandatory ~20%). Destination: Finland (tipping optional, not \
expected). Item for Americans visiting Finland: "Locals don't expect tips — your 20% \
will be received with mild puzzlement, not gratitude."
- Origin: Japan (silence comfortable). Destination: Finland (silence comfortable). \
Do NOT flag silence — both cultures share this default.
- Origin: UK (cannabis Class B). Destination: Thailand (drug-trafficking penalties \
historically include death). Flag the catastrophic step-up in stakes.

Produce a DifferentialBriefing with:

- by_area: MUST contain exactly 8 entries, one per area, in this order:
    driving, drugs_alcohol, money_tipping, religion, etiquette, communication,
    law_enforcement, health_food.
  Each entry has `area` (the key above) and `items` (a list).
  STRICT item limit: at most 4 items per area. Prioritise items in this order of severity
  (most serious first): death > physical_risk > prison_long > prison_short > fine > harassment > info > faux_pas.
  If an area has no meaningful differences worth flagging, set items to an empty list
  ([]) — but the entry itself MUST still be present.

Keep each item's description to 1-2 sentences. The dossier is your source; do not repeat \
the dossier wholesale.

For each item, copy through the severity (death/prison_long/prison_short/fine/faux_pas), \
locals_dont_know flag, and source_url from the source dossier when relevant.

Output strictly the requested structured object."""


async def generate_differential(
    origin_name: str,
    destination_name: str,
    origin_entries: dict[str, dict],
    destination_entries: dict[str, dict],
    *,
    api_key: str | None = None,
) -> DifferentialBriefing:
    """Run-time: given two complete dossiers, produce the differential.

    api_key=None falls back to ANTHROPIC_API_KEY env var (used by precache scripts).
    BYOK requests pass the user's key here so the call bills their account.
    """
    client = anthropic.AsyncAnthropic(max_retries=6, api_key=api_key)

    user_text = (
        f"ORIGIN: {origin_name}\n"
        f"DESTINATION: {destination_name}\n\n"
        f"ORIGIN DOSSIER (JSON):\n{_pretty_json(origin_entries)}\n\n"
        f"DESTINATION DOSSIER (JSON):\n{_pretty_json(destination_entries)}\n\n"
        "Produce the differential briefing now."
    )

    response = await client.messages.parse(
        model=DIFFERENTIAL_MODEL,
        max_tokens=DIFFERENTIAL_MAX_TOKENS,
        system=[
            {
                "type": "text",
                "text": DIFFERENTIAL_SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[{"role": "user", "content": user_text}],
        output_format=DifferentialBriefing,
    )

    if response.parsed_output is None:
        raise RuntimeError(
            f"generate_differential — parse failed; stop_reason={response.stop_reason}"
        )

    log.info(
        "differential %s -> %s — input=%d output=%d cache_read=%d",
        origin_name,
        destination_name,
        response.usage.input_tokens,
        response.usage.output_tokens,
        getattr(response.usage, "cache_read_input_tokens", 0) or 0,
    )

    return response.parsed_output


def _pretty_json(d: dict[str, dict]) -> str:
    import json
    # Sort keys for determinism (helps prompt caching for fixed pairs)
    return json.dumps(d, indent=2, sort_keys=True, ensure_ascii=False)


# ---------------- Country briefing (women's safety) ----------------

class CountryBriefingItem(_StrictModel):
    title: str
    description: str = Field(description="1-2 sentences. Factual, sober, sourced.")
    severity: Literal["death", "physical_risk", "prison_long", "prison_short", "fine", "harassment", "info", "faux_pas"]
    source_url: str | None = None
    source_org: str | None = Field(
        default=None,
        description="Short name of the citing organisation (e.g. 'UK FCDO', 'HarassMap Egypt', 'embassy of New Zealand').",
    )
    locals_dont_know: bool = False


class CountryBriefingSection(_StrictModel):
    section_key: Literal[
        "what_happens",
        "what_they_do",
        "dress_code",
        "period_contraception",
        "local_attitudes",
        "legal_pitfalls",
        "health_medical",
    ]
    items: list[CountryBriefingItem]


class CountryBriefing(_StrictModel):
    by_section: list[CountryBriefingSection]


COUNTRY_BRIEFING_SYSTEM_PROMPT = """You produce country safety briefings for Western women travelers.

READER PROFILE — assume this exactly:
A Western woman (US, UK, Canada, Australia, NZ, Western Europe) traveling to the named \
country for the first time. No local-language ability, no local contacts, default cultural \
assumptions from a low-context permissive Western society. She is statistically among the \
highest-risk traveler profiles: highly visible foreigner, perceived to have money, often \
assumed to share local women's cultural defaults around availability. Write so she gets the \
practical reality fast — what locals her age and gender would consider obvious that she \
doesn't yet know.

INPUT: a single destination country's dossier — up to 12 sourced area cells covering:
  driving, drugs_alcohol, money_tipping, religion, etiquette, communication,
  law_enforcement, health_food, personal_safety, dress_code, reproductive_health_basics,
  local_attitudes.

OUTPUT: a CountryBriefing structured into 7 sections, in this exact order:

  1. what_happens        — What local women report happens.
     Pulls from: personal_safety (harassment / assault / drink-spiking items),
                 local_attitudes (street-treatment patterns affecting Western women),
                 drugs_alcohol (drink-spiking sub-items only — not general drug law).
  2. what_they_do        — What local women actually do.
     Pulls from: personal_safety (apps, hotel norms, neighbourhoods to avoid),
                 driving (transit safety, ride-hail choices, taxi protocols).
  3. dress_code          — Full dress_code area. May fold in dress-relevant items from
                           religion (sacred-site dress) where useful.
  4. period_contraception — Full reproductive_health_basics. Do not invent items.
  5. local_attitudes     — Full local_attitudes. May fold in address-form / communication
                           items from etiquette or communication where relevant.
  6. legal_pitfalls      — "Avoid jail." Items women have to know about that could land
                           them in legal trouble.
     Pulls from: drugs_alcohol (drug laws, alcohol rules), law_enforcement (photo bans,
                 lese-majeste, blasphemy, visa overstay), driving (traffic-law penalties),
                 health_food (prescription-drug import rules — codeine, ADHD meds, etc.).
  7. health_medical      — Tap-water, vaccines, gyno access, common health issues — anything
                           from health_food not already in legal_pitfalls.

Items in money_tipping / etiquette / communication / religion may not have a clean home; \
fold relevant ones into the section above where they best fit, drop the rest. Items in \
the dossier that have no source_url should be dropped from the briefing entirely.

NON-NEGOTIABLE:
- Every output item retains its source_url from the source dossier. No source → drop.
- Do not invent items. Only items derivable from the input dossier.
- Within each section: sort by severity (death > physical_risk > prison_long > prison_short
  > fine > harassment > info > faux_pas). Cap at 6 items per section — pick the highest-stakes.
- Keep each item's description to 1-2 sentences. Don't repeat the dossier wholesale.
- Tone: factual, sober. Neither alarmist nor reassuring. Report what sources say.
- The section_key MUST exactly match one of the seven keys above. All 7 sections must
  appear in output even if items=[].
- source_org should be the short name of the citing source ("UK FCDO", "HarassMap Egypt",
  "Lonely Planet Thailand", "Reuters", etc.) — derive from the source_url's domain or
  context if not explicit.

Output strictly the CountryBriefing structured object."""


async def generate_country_briefing(
    country_name: str,
    dossier: dict[str, dict],
    *,
    api_key: str | None = None,
) -> CountryBriefing:
    """Run-time: given one country's full dossier (up to 12 areas), produce the
    women-safety country briefing structured into 7 sections.

    api_key=None falls back to ANTHROPIC_API_KEY env var. BYOK requests pass the
    user's key so the call bills their account.
    """
    client = anthropic.AsyncAnthropic(max_retries=6, api_key=api_key)

    user_text = (
        f"DESTINATION COUNTRY: {country_name}\n\n"
        f"DOSSIER (JSON):\n{_pretty_json(dossier)}\n\n"
        "Produce the CountryBriefing now."
    )

    response = await client.messages.parse(
        model=DIFFERENTIAL_MODEL,
        max_tokens=DIFFERENTIAL_MAX_TOKENS,
        system=[
            {
                "type": "text",
                "text": COUNTRY_BRIEFING_SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[{"role": "user", "content": user_text}],
        output_format=CountryBriefing,
    )

    if response.parsed_output is None:
        raise RuntimeError(
            f"generate_country_briefing — parse failed; stop_reason={response.stop_reason}"
        )

    log.info(
        "country briefing %s — input=%d output=%d cache_read=%d",
        country_name,
        response.usage.input_tokens,
        response.usage.output_tokens,
        getattr(response.usage, "cache_read_input_tokens", 0) or 0,
    )

    return response.parsed_output
