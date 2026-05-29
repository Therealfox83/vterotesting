# Hetta Huskies — Redesign Summary

**Updated:** 2026-05-28
**What this is:** A modern static redesign of hettahuskies.com, built as a pitch (built by **Vtero.ai**, hosted by **LinqProtocol**).
**Project dir:** `/home/debian/hetta-huskies/` · static `index.html` + `assets/{css,js,img}/`

## Live links
- **Pitch:** https://hetta.vteroaitesting.com/  *(Cloudflare bot challenge)*
- **Open mirror (share this):** https://hetta.avoid-jail.com/
- **Local:** `python3 -m http.server 8766` → `:8766`
- Cache versions: **`style.css?v=21` · `main.js?v=11`** (unified across all pages)

---

## What's on the site (sections)
Hero (Ken-Burns carousel) → Awards → Promise → Owners → Tours → More-than-mushing → A day on the trail → Meet the dogs → **Did you know?** → Adopt/Sponsor/Foster → Stay → Testimonials → Blog (live Medium feed) → Press → **Visit + map** → Booking → Footer.

## What was built / changed
| Area | Summary |
|---|---|
| **"Did you know?" section** | 6 husky-fact flip-cards; accessible disclosure (`aria-expanded`), grid-stacked, fact-checked copy |
| **Animation** | Ken Burns hero, staggered reveals, count-up stats, gentle parallax — all respect `prefers-reduced-motion` |
| **Images** | WebP + `<picture>` fallbacks (**−75%**, 8.7→2.2 MB); 5.3 MB unused parked in `_unused/` |
| **Photos re-sourced** | Kota, Cabin, 2 aurora shots, wilderness cabin (5 of 8) — from Hetta's own licensed galleries |
| **Map** | Real **OpenStreetMap Lapland outline**; Arctic Circle at true latitude; **ENF/KTT/RVN airports as plane icons w/ hover popups** linking to Finavia |
| **Arctic aurora wash** | Subtle green/purple/frost glow over the cream sections |
| **Footer** | Built by Vtero.ai (logo → **eu.vtero.ai**) · Hosted by LinqProtocol (→ linqai.com) |
| **Hero badges** | Trimmed to Sustainable Travel Finland only |
| **SEO** | Title/desc, canonical, OG (14) + Twitter card + 1200×630 OG image, JSON-LD `LocalBusiness`/`TouristAttraction`, hreflang ×5, `robots.txt`, `sitemap.xml` |
| **Analytics** | GA4 / Google-tag scaffold + **Consent Mode v2** + cookie banner (off until `GA4_ID` set) |
| **Quality** | Two adversarial review passes (QA + `/code-review`); all actionable findings fixed |

## Companion docs
- `SESSION-HANDOVER.md` — detailed handover + how to resume the Claude session
- `SEO-backlinks-plan.md` — off-page SEO / backlink + outreach roadmap

---

## Open items
1. **3 hi-res photos still needed** (originals): kota interior w/ fire, snowmobile, dogs-in-cabin
2. **Activate GA4** — set `var GA4_ID = 'G-XXXXXXXXXX'` in `index.html` (one line) + Search Console token
3. **Privacy/cookie policy page** (`/privacy/`) for the consent banner
4. **Meta/Facebook Pixel** — provide Pixel ID to wire in behind consent
5. **Backlink quick-wins** — Google Business Profile, TripAdvisor/Facebook links, partner outreach (see backlinks plan)

## Assumption to confirm
SEO canonical / `og:url` / sitemap point to **`https://www.hettahuskies.com`** (intended production domain), not the staging URL — one-line change if it should differ.
