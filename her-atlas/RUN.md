# Cross-Cultural Travel Briefing — running the MVP

## One-time setup (already done)
- `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`

## Set your Anthropic API key
```sh
export ANTHROPIC_API_KEY=sk-ant-...
```
Or copy `.env.example` to `.env` and export from there.

## Run
```sh
cd /home/debian/holidayapp
.venv/bin/uvicorn app:app --reload --host 127.0.0.1 --port 8765
```
Open `http://127.0.0.1:8765`.

## What to expect on a fresh briefing
- The call uses `claude-opus-4-7` with adaptive thinking + the `web_search_20260209` tool.
- First call for a (from, to) pair takes ~30–90 seconds (Claude is searching official travel advisories to ground the legal items). Cost is roughly **$0.10–$0.20**.
- The result is cached in `data/cache.sqlite` for 30 days; repeat requests for the same pair are instant and free.
- Tick "Force refresh" to bypass the cache.

## Where to look when things misbehave
- `data/cache.sqlite` — the SQLite cache. Delete to start fresh.
- `claude_client.py` — the system prompt and Claude call. Tweak the prompt here.
- Uvicorn logs print token usage per call (`cache_read`, `cache_write`) — useful for verifying the system-prompt cache is hitting on repeat country pairs.
