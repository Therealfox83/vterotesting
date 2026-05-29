"""Top-50 tourist destinations.

Ranked by UNWTO international tourist arrivals + cultural significance.
This list intentionally focuses on where travelers actually go; smaller
or less-visited countries are excluded.
"""

import re

COUNTRIES: list[tuple[str, str]] = [
    ("AE", "United Arab Emirates"),
    ("AR", "Argentina"),
    ("AT", "Austria"),
    ("AU", "Australia"),
    ("BE", "Belgium"),
    ("BR", "Brazil"),
    ("CA", "Canada"),
    ("CH", "Switzerland"),
    ("CL", "Chile"),
    ("CN", "China"),
    ("CR", "Costa Rica"),
    ("CU", "Cuba"),
    ("CZ", "Czechia"),
    ("DE", "Germany"),
    ("DK", "Denmark"),
    ("DO", "Dominican Republic"),
    ("EG", "Egypt"),
    ("ES", "Spain"),
    ("FI", "Finland"),
    ("FR", "France"),
    ("GB", "United Kingdom"),
    ("GR", "Greece"),
    ("HK", "Hong Kong"),
    ("HR", "Croatia"),
    ("HU", "Hungary"),
    ("ID", "Indonesia"),
    ("IE", "Ireland"),
    ("IL", "Israel"),
    ("IN", "India"),
    ("IT", "Italy"),
    ("JM", "Jamaica"),
    ("JP", "Japan"),
    ("KR", "South Korea"),
    ("LK", "Sri Lanka"),
    ("MA", "Morocco"),
    ("MX", "Mexico"),
    ("MY", "Malaysia"),
    ("NL", "Netherlands"),
    ("NO", "Norway"),
    ("NZ", "New Zealand"),
    ("PE", "Peru"),
    ("PH", "Philippines"),
    ("PL", "Poland"),
    ("PT", "Portugal"),
    ("RU", "Russia"),
    ("SA", "Saudi Arabia"),
    ("SE", "Sweden"),
    ("SG", "Singapore"),
    ("TH", "Thailand"),
    ("TR", "Turkey"),
    ("US", "United States"),
    ("VN", "Vietnam"),
    ("ZA", "South Africa"),
]

CODE_TO_NAME: dict[str, str] = dict(COUNTRIES)


def name_for(code: str) -> str:
    return CODE_TO_NAME.get(code, code)


def slugify(name: str) -> str:
    """Clean, stable URL slug for a country name: 'South Korea' -> 'south-korea'."""
    s = name.lower().replace("&", "and")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s


# Per-country clean URLs for SEO-friendly, shareable pages (/thailand, /south-korea, …).
CODE_TO_SLUG: dict[str, str] = {code: slugify(name) for code, name in COUNTRIES}
SLUG_TO_CODE: dict[str, str] = {slug: code for code, slug in CODE_TO_SLUG.items()}
