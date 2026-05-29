"""FastAPI entry point — Her Atlas: sourced safety briefings for women travelling.

The web app is READ-ONLY: it serves briefings that the offline precache
(precache_women.py) has already generated into data/cache.sqlite. It never spends
Claude credits itself, so there is no rate limit on serving — Cloudflare handles flood
protection in front. New content arrives by running the precache, not via the web.
"""

from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

import db
import kb_db
from areas import AREAS, WOMEN_AREAS
from countries import CODE_TO_NAME, CODE_TO_SLUG, COUNTRIES, SLUG_TO_CODE

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app")

BASE_URL = os.environ.get("BASE_URL", "https://her-atlas.com").rstrip("/")
REPORTS_PATH = Path(__file__).parent / "data" / "reports.jsonl"

app = FastAPI(title="Her Atlas")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")

# ----------------------------------------------------------------------------
# Security + caching headers on every response (a plain static/app server can't
# otherwise set these). Resource loading is kept permissive enough for the current
# Tailwind Play CDN + Google Fonts + GA; tighten once Tailwind is built locally.
# ----------------------------------------------------------------------------
CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.tailwindcss.com "
    "https://www.googletagmanager.com https://www.google-analytics.com; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com data:; "
    "img-src 'self' data: https:; "
    "connect-src 'self' https://www.google-analytics.com https://*.google-analytics.com "
    "https://www.googletagmanager.com; "
    "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
)


@app.middleware("http")
async def security_and_cache_headers(request: Request, call_next):
    resp = await call_next(request)
    h = resp.headers
    h.setdefault("X-Content-Type-Options", "nosniff")
    h.setdefault("X-Frame-Options", "DENY")
    h.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    h.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    h.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    h.setdefault("Content-Security-Policy", CSP)
    path = request.url.path
    if path.startswith("/static/"):
        h.setdefault("Cache-Control", "public, max-age=86400")
    elif path.startswith("/api/"):
        h.setdefault("Cache-Control", "no-store")
    elif request.method == "GET" and resp.status_code == 200:
        # Cached briefings change rarely; let the browser/edge hold them briefly.
        h.setdefault("Cache-Control", "public, max-age=600")
    return resp


# ----------------------------------------------------------------------------
# Presentation constants (mirror the client-side maps in index.html)
# ----------------------------------------------------------------------------
SECTIONS_META = [
    ("what_happens", "Local women report", "Documented harassment, assault, drink-spiking patterns — sourced."),
    ("what_they_do", "Local women suggest", "Which apps, which neighbourhoods, which protocols."),
    ("dress_code", "Dress code", "Legal, religious, social — by venue."),
    ("period_contraception", "Period & contraception", "Brand names, where to buy, prescription rules."),
    ("local_attitudes", "Local attitudes", "How visibly-Western women are read here."),
    ("legal_pitfalls", "Legal pitfalls", "Drug laws, photo bans, dress laws, prescription import rules."),
    ("health_medical", "Health & medical", "Tap water, vaccines, gynaecologist access."),
]
SEV_LABEL = {
    "death": "Death penalty", "physical_risk": "Physical risk", "prison_long": "Long prison",
    "prison_short": "Short prison", "fine": "Fine", "harassment": "Harassment",
    "info": "Info", "faux_pas": "Faux pas",
}
SEV_CLASS = {
    "death": "pill-death", "physical_risk": "pill-physical-risk", "prison_long": "pill-prison-long",
    "prison_short": "pill-prison-short", "fine": "pill-fine", "harassment": "pill-harassment",
    "info": "pill-info", "faux_pas": "pill-faux-pas",
}
SEV_ORDER = {
    "death": 0, "physical_risk": 1, "prison_long": 2, "prison_short": 3,
    "fine": 4, "harassment": 5, "info": 6, "faux_pas": 7,
}

WOMEN_MODE_AREA_COUNT = len(AREAS) + len(WOMEN_AREAS)


class BriefingRequest(BaseModel):
    destination: str


def _source_host(url: str | None) -> str:
    if not url:
        return ""
    try:
        host = urlparse(url).hostname or ""
        return host[4:] if host.startswith("www.") else host
    except Exception:  # noqa: BLE001
        return ""


def _shape_item(it: dict) -> dict:
    sev = it.get("severity") if it.get("severity") in SEV_LABEL else "faux_pas"
    return {
        "title": it.get("title", ""),
        "description": it.get("description", ""),
        "severity": sev,
        "sev_label": SEV_LABEL[sev],
        "sev_class": SEV_CLASS[sev],
        "source_url": it.get("source_url"),
        "source_host": it.get("source_org") or _source_host(it.get("source_url")),
        "locals_dont_know": bool(it.get("locals_dont_know")),
    }


def _sort_key(it: dict):
    return (SEV_ORDER.get(it["severity"], 9), 0 if it["locals_dont_know"] else 1)


def _build_country_view(code: str) -> dict | None:
    payload = db.get_country_payload(code)
    if not payload:
        return None
    by_section = payload["briefing"].get("by_section", [])
    items_by_key = {s.get("section_key"): s.get("items", []) for s in by_section}
    sections, all_items = [], []
    for key, title, blurb in SECTIONS_META:
        items = sorted((_shape_item(i) for i in items_by_key.get(key, [])), key=_sort_key)
        for it in items:
            all_items.append({**it, "section_title": title})
        if items:
            sections.append({"key": key, "title": title, "blurb": blurb, "cards": items})
    top5 = sorted(
        (i for i in all_items if i["severity"] not in ("info", "faux_pas")), key=_sort_key
    )[:5]
    return {"code": code, "name": CODE_TO_NAME[code], "generated_at": payload["generated_at"],
            "sections": sections, "top5": top5}


def _cached_countries() -> list[tuple[str, str, str]]:
    """(code, name, slug) for every published country, ordered by name. No TTL filter."""
    codes = set(db.list_cached_countries_all())
    return sorted(((c, n, CODE_TO_SLUG[c]) for c, n in COUNTRIES if c in codes), key=lambda r: r[1])


# ----------------------------------------------------------------------------
# Pages
# ----------------------------------------------------------------------------
@app.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    cached = _cached_countries()
    coverage = kb_db.coverage_by_country()
    countries_complete = sum(1 for n in coverage.values() if n >= WOMEN_MODE_AREA_COUNT)
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "cached_countries": cached,                       # [(code, name, slug)]
            "ready_count": len(cached),
            "all_count": len(COUNTRIES),
            "total_cells_needed": len(COUNTRIES) * WOMEN_MODE_AREA_COUNT,
            "total_cells_present": sum(coverage.values()),
            "areas": [{"key": a.key, "name": a.name, "icon": a.icon} for a in AREAS + WOMEN_AREAS],
            "countries_complete": countries_complete,
        },
    )


@app.get("/about", response_class=HTMLResponse)
async def about(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "about.html", {})


@app.get("/sitemap.xml")
async def sitemap() -> Response:
    urls = [(f"{BASE_URL}/", None), (f"{BASE_URL}/about", None)]
    for code, _name, slug in _cached_countries():
        ts = db.country_generated_at(code)
        lastmod = datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat() if ts else None
        urls.append((f"{BASE_URL}/{slug}", lastmod))
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, lastmod in urls:
        parts.append("  <url>")
        parts.append(f"    <loc>{loc}</loc>")
        if lastmod:
            parts.append(f"    <lastmod>{lastmod}</lastmod>")
        parts.append("  </url>")
    parts.append("</urlset>")
    return Response("\n".join(parts), media_type="application/xml")


@app.get("/robots.txt")
async def robots() -> PlainTextResponse:
    # NOTE: Cloudflare may serve its own managed robots.txt at the edge and override this.
    return PlainTextResponse(f"User-agent: *\nAllow: /\n\nSitemap: {BASE_URL}/sitemap.xml\n")


# ----------------------------------------------------------------------------
# JSON API
# ----------------------------------------------------------------------------
@app.post("/api/briefing")
async def briefing(request: Request, req: BriefingRequest) -> JSONResponse:
    """Serve a precached briefing as JSON. Read-only — no generation, no credit cost."""
    code = req.destination.upper()
    if code not in CODE_TO_NAME:
        raise HTTPException(status_code=400, detail="Unknown country code")
    payload = db.get_country_payload(code)
    if payload is None:
        raise HTTPException(
            status_code=503,
            detail=f"{CODE_TO_NAME[code]} isn't published yet — check back shortly.",
        )
    return JSONResponse(
        {
            "from_cache": True,
            "generated_at": payload["generated_at"],
            "destination": code,
            "destination_name": CODE_TO_NAME[code],
            "slug": CODE_TO_SLUG[code],
            "briefing": payload["briefing"],
        }
    )


@app.post("/api/report")
async def report(request: Request, country: str = Form(""), message: str = Form("")) -> HTMLResponse:
    """Reader-submitted correction. Appended to data/reports.jsonl (no email needed)."""
    message = (message or "").strip()[:2000]
    country = (country or "").strip().upper()[:2]
    if not message:
        raise HTTPException(status_code=400, detail="Message is required")
    entry = {
        "ts": int(time.time()),
        "country": country if country in CODE_TO_NAME else "",
        "message": message,
        "ua": request.headers.get("user-agent", "")[:300],
        "ip": request.headers.get("cf-connecting-ip", ""),
    }
    try:
        REPORTS_PATH.parent.mkdir(parents=True, exist_ok=True)
        with REPORTS_PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001
        log.exception("failed to write report")
    log.info("error report received for %s", entry["country"] or "?")
    back = f"/{CODE_TO_SLUG[country]}" if country in CODE_TO_SLUG else "/"
    return HTMLResponse(
        f"<!doctype html><meta charset=utf-8><title>Thank you</title>"
        f"<meta name=viewport content='width=device-width, initial-scale=1'>"
        f"<body style=\"font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:34rem;"
        f"margin:18vh auto;padding:0 1.5rem;text-align:center;color:#1A1A1A\">"
        f"<h1 style='font-weight:600'>Thank you.</h1>"
        f"<p style='color:#6e6e73'>Your note has been logged — we read every one. "
        f"<a href='{back}' style='color:#D4537E'>Back to the briefing</a>.</p></body>"
    )


@app.get("/api/coverage")
async def coverage() -> JSONResponse:
    cov = kb_db.coverage_by_country()
    return JSONResponse(
        {
            "areas_per_country": WOMEN_MODE_AREA_COUNT,
            "total_countries": len(COUNTRIES),
            "total_cells": sum(cov.values()),
            "countries_complete": sum(1 for n in cov.values() if n >= WOMEN_MODE_AREA_COUNT),
            "published": len(db.list_cached_countries_all()),
            "by_country": {code: cov.get(code, 0) for code, _ in COUNTRIES},
        }
    )


@app.get("/api/cached-countries")
async def cached_countries_endpoint() -> JSONResponse:
    """Published countries (what the dropdown + links show). No TTL filter."""
    rows = [[code, name, slug] for code, name, slug in _cached_countries()]
    return JSONResponse({"cached": rows})


@app.get("/api/country/{code}")
async def country_dossier(code: str) -> JSONResponse:
    """Full 12-area dossier for one country (KB inspection)."""
    code = code.upper()
    if code not in CODE_TO_NAME:
        raise HTTPException(status_code=404, detail="Unknown country code")
    missing = kb_db.missing_cells_for_women_mode(code)
    dossier = kb_db.get_full_dossier(code)
    return JSONResponse(
        {
            "country": code,
            "complete": not missing,
            "missing": missing,
            "have": sorted(dossier.keys()),
            "dossier": dossier if not missing else None,
        }
    )


# ----------------------------------------------------------------------------
# Per-country SEO page — MUST be registered last (it is a catch-all single segment).
# ----------------------------------------------------------------------------
@app.get("/{slug}", response_class=HTMLResponse)
async def country_page(request: Request, slug: str) -> HTMLResponse:
    code = SLUG_TO_CODE.get(slug.lower())
    if not code:
        raise HTTPException(status_code=404, detail="Page not found")
    view = _build_country_view(code)
    if not view:
        raise HTTPException(
            status_code=404,
            detail=f"{CODE_TO_NAME.get(code, slug)} isn't published yet — check back shortly.",
        )
    name, slug = view["name"], CODE_TO_SLUG[code]
    canonical = f"{BASE_URL}/{slug}"
    dt = datetime.fromtimestamp(view["generated_at"], tz=timezone.utc)
    generated_human = dt.strftime("%-d %B %Y")
    generated_iso = dt.date().isoformat()

    intro = (
        f"Heading to {name}? Here's what Western women travellers should know before they go — "
        f"the harassment patterns local women report, how to dress by venue, where to buy period "
        f"and contraception supplies, the legal pitfalls, and the health basics. Every item is sourced and linked."
    )
    meta_description = (
        f"Sourced safety briefing for women travelling to {name}: harassment patterns local women report, "
        f"dress code by venue, period & contraception access, legal pitfalls and health — from embassy "
        f"advisories and local women's organisations."
    )[:300]
    jsonld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": f"{name}: safety for women travellers",
            "description": meta_description,
            "datePublished": generated_iso,
            "dateModified": generated_iso,
            "inLanguage": "en",
            "isAccessibleForFree": True,
            "author": {"@type": "Organization", "name": "Her Atlas"},
            "publisher": {"@type": "Organization", "name": "Her Atlas"},
            "mainEntityOfPage": {"@type": "WebPage", "@id": canonical},
            "about": {"@type": "Country", "name": name},
        },
        ensure_ascii=False,
    ).replace("</", "<\\/")

    return templates.TemplateResponse(
        request,
        "country.html",
        {
            "country_name": name,
            "slug": slug,
            "country_code": code,
            "canonical_url": canonical,
            "page_title": f"{name} Safety for Women Travellers — Her Atlas",
            "og_title": f"{name}: safety for women travellers",
            "meta_description": meta_description,
            "og_image": f"{BASE_URL}/static/og/{slug}.png",
            "intro": intro,
            "generated_human": generated_human,
            "top5": view["top5"],
            "sections": view["sections"],
            "jsonld": jsonld,
        },
    )
