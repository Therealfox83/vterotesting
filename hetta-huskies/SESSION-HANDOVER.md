# Hetta Huskies Redesign — Session Handover

**Date:** 2026-05-28
**Project dir:** `/home/debian/hetta-huskies/`
**Live (pitch):** https://hetta.vteroaitesting.com/  *(behind Cloudflare bot challenge)*
**Live (open mirror):** https://hetta.avoid-jail.com/  *(no bot challenge — use to share/preview)*
**Served locally:** `python3 -m http.server 8766` (nohup) → port 8766, exposed via persistent `cloudflared` service.

---

## What shipped this session

**New content**
- **"Did you know?" husky-facts section** (`#facts`) — 6 flip-cards (click/tap/keyboard), disclosure pattern (`aria-expanded` + `aria-hidden` back face), grid-stacked faces, always-visible "Flip →" hint. Copy fact-checked & softened.

**Animation polish** (all behind `prefers-reduced-motion`)
- Ken Burns zoom on hero (eases back in sync with crossfade, restarts each loop)
- Staggered scroll reveals (incl. more/adopt cards), count-up on stats & breed %s, gentle parallax on "day on the trail" images.

**Performance / images**
- **WebP pipeline**: every content image wrapped in `<picture>` w/ JPEG fallback — **8.7 MB → 2.2 MB (-75%)**.
- `picture { display: contents }` + retargeted hero `:nth-of-type` selectors (fixed an awards/carousel regression).
- Parked 5.3 MB of unused images in `_unused/`.

**Photo re-sourcing** (Task 5 — from hettahuskies.com's own media galleries, properly licensed)
- ✅ Kota card → `kota-snow.jpg` (snowy Sámi kota)
- ✅ Backcountry Cabin → `cabin-gold.jpg` (golden-hour cabin)
- ✅ "Aurora on the cabin window" moment → `aurora-farm.jpg` (was a **200×200** thumbnail)
- ✅ Northern Lights tour card → `aurora-sky.jpg`
- ✅ 2-Day Polar Tour card → `wilderness-cabin.jpg`
- ⏳ **Still low-res, need originals:** `sm-Antiskota` (kota interior w/ fire), `sm-sisanki` (snowmobile), `kotadogs` (dogs in cabin) — not in their public galleries.

**Map** (`#visit`)
- Rebuilt from the **real OpenStreetMap Lapland (Lappi) boundary** (17,577 pts → 307). Arctic Circle drawn at true latitude (just south of Rovaniemi). Three airports as **plane icons with hover/tap popups** (name, IATA+ICAO, distance, link to Finavia): ENF, KTT, RVN. Aurora "inside the circle" band, compass, accurate 100 km scale.

**Branding / footer**
- Footer credit: **Built by [Vtero logo] · Hosted by LinqProtocol** (LinqProtocol → linqai.com, Vtero → vtero.ai). Logo white, 1.3em. Heart removed.
- Hero trust badges trimmed to **Sustainable Travel Finland** only.

**Style**
- **Arctic aurora wash** over the cream/neutral sections (subtle green/purple/frost glows).
- Removed the open-meteo attribution link from the live-weather block.

**SEO** (technical/on-page — complete)
- Optimised title + meta description; canonical; robots meta; geo meta.
- Open Graph (14 tags) + Twitter card + generated `assets/img/og-cover.jpg` (1200×630).
- JSON-LD `TouristAttraction`/`LocalBusiness` (address, geo, founders, awards, sameAs, languages).
- `hreflang` ×5 (en/fr/de/fi/es + x-default), `robots.txt`, `sitemap.xml`.
- Off-page roadmap: **`SEO-backlinks-plan.md`** (directories, citations, partner/press outreach templates).

**Analytics**
- **GA4 / Google tag scaffold** with **Consent Mode v2** + cookie banner. Currently OFF (`GA4_ID = ''`) → no cookies/requests until activated.

**Quality**
- Two adversarial review passes (QA + `/code-review`) — 24 + 18 findings, all actionable ones fixed.

---

## TODO tomorrow (prioritised)

1. **Eyeball the live site** (open mirror above) — especially the map labels, aurora wash intensity, and the new photos. Nudge anything that looks off.
2. **Activate GA4** — set `var GA4_ID = 'G-XXXXXXXXXX'` in `index.html` (one line). Uncomment the `google-site-verification` meta for Search Console.
3. **Privacy/cookie policy page** (`/privacy/`) — needed for the consent banner to be fully compliant. *(Not yet created — can be drafted.)*
4. **3 remaining hi-res photos** — supply originals for kota-interior, snowmobile, dogs-in-cabin (drop in Drive).
5. **Meta/Facebook Pixel** — provide Pixel ID to wire in behind the existing consent banner (optional).
6. **Start the backlink quick-wins** — Google Business Profile, fix TripAdvisor/Facebook website links, email the 6 footer partners (see `SEO-backlinks-plan.md`).

---

## Assumptions to confirm
- **SEO canonical / og:url / sitemap point to `https://www.hettahuskies.com`** (the intended production domain), *not* the vteroaitesting staging URL. If this site will live elsewhere, tell Claude and it's a one-command base-URL swap.

## How to resume this Claude session
From `/home/debian` over SSH:
```bash
claude --resume      # pick this session from the list
# or
claude --continue    # jump back into the most recent session
```
Work is all on disk; the live site runs independently of the terminal. For disconnect-proofing next time, run Claude inside `tmux`.

## Cache versions (bump on edit so changes go live)
- `style.css?v=21` · `main.js?v=11` (unified across index + all 7 subpages, 2026-05-29)
