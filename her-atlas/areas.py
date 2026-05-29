"""The 8 areas of cross-cultural concern.

Each area has a stable `key` (used as DB primary key), a `name` for display,
and a `focus` block that is interpolated into the research prompt so Claude
knows what specifically to look for. The focus blocks were tuned to surface
hidden gotchas (the locals-don't-know category that is the highest-value
output of this knowledge base).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Area:
    key: str
    name: str
    icon: str
    focus: str


AREAS: list[Area] = [
    Area(
        key="driving",
        name="Driving & roads",
        icon="🚗",
        focus=(
            "Vehicle and road law, including: standard and conditional speed limits "
            "(seasonal/winter, urban, motorway, residential), blood alcohol limits "
            "(general and provisional/new-driver), child-seat rules, mandatory daytime "
            "headlights, winter-tyre and chain rules, dashcam legality (some countries "
            "ban them), International Driving Permit requirements, toll / vignette / "
            "low-emission-zone systems, alcohol-while-driving traps (passenger drinking, "
            "open container), and what happens if police pull you over. "
            "ESPECIALLY: surface seasonal or location-dependent rules that are NOT "
            "re-signposted and that even residents commonly forget (the canonical "
            "example is Finland's winter speed-limit reduction from 100 to 80 km/h)."
        ),
    ),
    Area(
        key="drugs_alcohol",
        name="Drugs & alcohol",
        icon="🍷",
        focus=(
            "Drug schedules and penalties (especially Class A / Schedule 1 substances, "
            "trafficking thresholds, death-penalty jurisdictions), cannabis legal "
            "status (recreational, medical, decriminalised, illegal — note that Thai "
            "law shifted recently and is nuanced), kratom and khat status, alcohol-"
            "purchase regimes (state monopolies like Alko/Systembolaget, dry days, "
            "Sunday/Sabbath restrictions, on/off-licence hours), drinking age, "
            "drinking-in-public laws, e-cigarettes and vapes (illegal in Singapore, "
            "Thailand, India, others). Surface penalties travelers from permissive "
            "countries genuinely don't expect."
        ),
    ),
    Area(
        key="money_tipping",
        name="Money, payments & tipping",
        icon="💰",
        focus=(
            "Tipping norms (expected percentage, who, when, whether it's insulting "
            "to tip), card vs cash dominance, currency declaration thresholds at "
            "entry/exit, ATM withdrawal limits and fees, regional currencies (Hong "
            "Kong dollar vs Yuan), haggling expectations in markets vs fixed-price "
            "shops, Sunday or Sabbath closing, public holidays affecting business "
            "hours, VAT/GST refund schemes for tourists, restaurant service charges "
            "vs tip, taxi/rideshare conventions, exit fees at borders."
        ),
    ),
    Area(
        key="religion",
        name="Religion & sacred spaces",
        icon="🛐",
        focus=(
            "Dominant religions and their visible influence, dress codes for "
            "temples/mosques/churches/synagogues (covering shoulders, head, knees), "
            "shoes-off rules, photography rules inside or of sacred sites, treatment "
            "of religious figures and items (touching monks, pointing feet at "
            "Buddha statues, the Qur'an, the cross), holy-day observance affecting "
            "business hours, fasting periods (Ramadan daytime eating, Yom Kippur), "
            "Sabbath restrictions, blasphemy laws and apostasy laws in strict "
            "jurisdictions, prayer-call expectations."
        ),
    ),
    Area(
        key="etiquette",
        name="Social etiquette & body language",
        icon="🤝",
        focus=(
            "Greetings (handshake firmness, bow depth, cheek kisses — how many, "
            "which side, wai, namaste), gestures that have DIFFERENT meanings in "
            "different cultures (thumbs-up, OK sign, beckoning with index finger, "
            "head wobble, V-sign with palm facing in vs out), personal space, "
            "queueing norms, table manners (chopstick taboos, eating with hands, "
            "left/right hand use, finishing your plate vs leaving food, slurping), "
            "gift-giving (numbers to avoid like 4 in East Asia, colours, items "
            "considered taboo such as clocks or sharp objects), shoes-off rules "
            "for homes, hat-wearing indoors."
        ),
    ),
    Area(
        key="communication",
        name="Communication & language",
        icon="💬",
        focus=(
            "Languages spoken, English prevalence among the general population vs "
            "tourist areas, formal vs informal address (Sie/du, vous/tu, -san, "
            "academic titles in German-speaking countries, -ji in India), "
            "directness vs indirectness norms, small-talk acceptability (Finnish "
            "and Japanese reservedness vs American/British small talk), taboo "
            "conversational topics (politics, royalty, war history, religion, "
            "Taiwan/Tibet in China, the 1971 war in South Asia), volume of speech "
            "in public, silence comfort, written-character conventions for names."
        ),
    ),
    Area(
        key="law_enforcement",
        name="Law enforcement & sensitive areas",
        icon="🚓",
        focus=(
            "Police behaviour and expectations (cooperative vs confrontational, "
            "bribery culture — never an issue in Nordics, recurring in some "
            "developing countries), ID-carrying requirements (mandatory in much "
            "of continental Europe), what to do if stopped, photography "
            "restrictions (military bases, government buildings, royal palaces, "
            "embassies, certain bridges, airports, demonstrations), lèse-majesté "
            "laws (Thailand, Cambodia, Saudi Arabia, others), demonstrations and "
            "political assembly rules, drone restrictions, dashcam restrictions, "
            "border-crossing electronics inspection, visa overstay penalties."
        ),
    ),
    Area(
        key="health_food",
        name="Health, food & medications",
        icon="💊",
        focus=(
            "Tap-water safety, food restrictions tied to religion or law (pork "
            "in Muslim countries, beef in India for Hindus, alcohol in cooking), "
            "Ramadan / Yom Kippur / Lent affecting daytime food availability, "
            "PRESCRIPTION DRUG RULES that catch travelers — codeine illegal in "
            "Japan, ADHD stimulants (Adderall) banned or tightly restricted in "
            "Japan/Korea, sleeping pills and benzodiazepines controlled, common "
            "OTC cold remedies (pseudoephedrine) controlled, melatonin status — "
            "and how to bring legitimate medications legally (doctor's letter, "
            "Yakkan Shoumei import certificate for Japan), vaccinations required "
            "or recommended (yellow fever certificate, etc.), insurance/healthcare "
            "cost surprises."
        ),
    ),
]

WOMEN_AREAS: list[Area] = [
    Area(
        key="personal_safety",
        name="Personal safety",
        icon="🛡️",
        focus=(
            "Risk patterns specifically affecting visibly-foreign Western women — what "
            "makes a Western woman conspicuous here and what risk that conspicuousness "
            "creates. Required content: documented street-harassment / groping prevalence "
            "with year and source (embassy advisory, local women's-rights org, published "
            "study, government stat); drink-spiking patterns — which nightlife districts "
            "and venues are repeatedly named in police or embassy advisories; ride-hail "
            "and taxi assault patterns + which apps local women actually use (Egypt Pink "
            "Taxi, Mumbai Sakha, Saudi Careem Captinaa, Mexico Laudrive, Uber Women+ "
            "pilots); transit safety, including women-only metro/train carriages and the "
            "hours they apply; specific scams that target solo Western women by name "
            "(tea-house bills in Beijing/Shanghai, gem-shop scams in Bangkok, fake-guide "
            "scams in Marrakech, taxi-meter scams); hotel/accommodation safety norms — "
            "chains with women-only floors, key-card protocols, unmarried-couple booking "
            "realities. Behaviours from her home country that read locally as signals of "
            "availability or naivety. Cite year and source for each item. Distinguish "
            "statistical risk from anecdote. Surface what local women actually do — not "
            "what Western guidebooks tell them to do."
        ),
    ),
    Area(
        key="dress_code",
        name="Dress code",
        icon="🧣",
        focus=(
            "Anchor: the Western default of bare shoulders, bare legs, form-fitting "
            "clothing, visible bra straps, swimwear in public is the baseline being "
            "deviated from. Three distinct layers: (1) LEGAL — explicit dress laws and "
            "current penalties (Iran headscarf law and recent enforcement, Saudi "
            "public-decency provisions, Sudan/Aceh local ordinances, France's full-face "
            "veil ban). (2) INSTITUTIONAL — religious-site entry rules (mosques, "
            "Orthodox/Catholic churches, Buddhist temples, Sikh gurdwaras, Jewish "
            "Western Wall — what's required, what's enforced vs nominal); government "
            "buildings; courts. (3) SOCIAL — what attracts unwanted attention vs blends "
            "in, by venue (street / beach / business / nightlife), by neighbourhood, "
            "by hour. What she packed thinking would be fine, that isn't. Specific "
            "items local women recommend (long lightweight scarf as multipurpose item; "
            "modest swimwear conventions where they apply; topless beach norms — legal, "
            "done, done by tourists only). Cite each source."
        ),
    ),
    Area(
        key="reproductive_health_basics",
        name="Period & contraception access",
        icon="🌸",
        focus=(
            "Period products: tampon availability with specific BRAND NAMES she can ask "
            "for in a pharmacy (genuinely hard to find in Japan, Korea, much of India, "
            "rural Latin America — note concretely); pad availability and whether brands "
            "are scented / unscented / with-applicator; menstrual cup acceptance + where "
            "to buy. Where to actually buy — pharmacy chain names, supermarket chain "
            "names, konbini, or nowhere. Cultural disposal norms (bin vs flush — Asia, "
            "much of Latin America, parts of Europe use bin). Religious-site or public "
            "context restrictions during menstruation if any (some Hindu temples). "
            "Contraception: condom availability and where purchased without awkwardness; "
            "hormonal-pill rules (OTC in much of Latin America, prescription in Japan / "
            "UK / much of Europe); morning-after pill rules — timing matters (OTC in "
            "most of Europe/US, prescription in Japan, restricted in Honduras / "
            "Nicaragua / Philippines). Long-acting contraception care if traveling "
            "extended periods. ABORTION IS EXPLICITLY OUT OF SCOPE — do not cover it."
        ),
    ),
    Area(
        key="local_attitudes",
        name="Local attitudes & social climate",
        icon="🌐",
        focus=(
            "Primary lens: how a visibly-Western woman is read by locals. Are solo "
            "Western women common or stared-at? Are Western women presumed to be sex "
            "tourists in specific contexts (a real and documented issue in parts of "
            "Southeast Asia, Caribbean, East Africa)? Are women expected to be "
            "accompanied at certain venues, hours, or events? What address forms locals "
            "use for foreign women (Madame, Signora, -san, ma'am). Context for friends "
            "or partners she may travel with: cultural climate around visible Muslim / "
            "Jewish / Sikh / Hindu travelers; interracial couples; visibly LGBTQ+ "
            "people (current legal status + social attitudes — informational, for "
            "destination choice or where she may be misperceived); race-based treatment "
            "patterns where documented (e.g. Black women's reported experiences in East "
            "Asia, South Asian travelers in Gulf states). Cite local women's-rights "
            "orgs, embassy reports, current news, peer-reviewed sources. Distinguish "
            "official policy from informal social reality."
        ),
    ),
]

AREAS_BY_KEY: dict[str, Area] = {a.key: a for a in AREAS}
WOMEN_AREAS_BY_KEY: dict[str, Area] = {a.key: a for a in WOMEN_AREAS}
ALL_AREAS_BY_KEY: dict[str, Area] = {**AREAS_BY_KEY, **WOMEN_AREAS_BY_KEY}


def assert_areas_are_eight() -> None:
    assert len(AREAS) == 8, f"expected 8 core areas, got {len(AREAS)}"
    assert len({a.key for a in AREAS}) == 8, "core area keys must be unique"
    assert len(WOMEN_AREAS) == 4, f"expected 4 women areas, got {len(WOMEN_AREAS)}"
    assert len({a.key for a in WOMEN_AREAS}) == 4, "women area keys must be unique"
    assert AREAS_BY_KEY.keys().isdisjoint(WOMEN_AREAS_BY_KEY.keys()), "area keys must not collide"


assert_areas_are_eight()
