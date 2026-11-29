# Architecture (one page)

> **Current scope (2026-11-28, D-009/D-010/D-013):** France only, long only, free sources, LLM via the
> user's Claude subscription. Active sources: ESMA FIRDS (universe), info-financiere.gouv.fr (all French
> regulated filings, the event trigger), IR sites, filings.xbrl.org (ESEF cross-check), IBKR (contract
> resolution; price history TBD). EDGAR, the paid feed and borrow checks are designed but switched off.
> French issuers publish mostly at 07:00–08:00 and 17:35–18:00 CET, so the daily run also sweeps the
> previous evening's filings.

## Data flow
```
 SOURCES                 INGEST                    STORE                     THINK                         OUTPUT
 IR sites ──┐   adapters per IR platform    ┌─ raw/ (SHA-256 files)    classify → extract (cheap LLM,   scores ─► state machine ─► call log
 EDGAR ─────┤   + generic crawler           │                          pydantic JSON) → validate        │          (gate, hysteresis)
 ESEF ──────┼─► change detection ──────────►├─ documents (url, hash,   → normalise (periods, FX,        ▼
 Feed ──────┤   (RSS/sitemap/hash diff)     │   first_seen, class)      GAAP/IFRS, adj vs reported)    memos (strong LLM, cites fact IDs)
 IBKR ──────┤   politeness: robots.txt,     ├─ facts (append-only,              │                          │
 RNS/MAR ───┤   1 req/3s/domain             │   every number + provenance)      ▼                          ▼
 Webcasts ──┘   audio → local Whisper       └─ events, guidance, calls    signals (pure Python, as-of t)  daily digest 08:00 (email/Telegram)
```

## Storage (DuckDB, one file)
- **documents**: url, sha256, company, doc_type, language, first_seen, last_seen, fetch metadata.
- **facts**: one row per number: company, metric, period (start/end, fiscal label), value, unit, currency, basis (reported/adjusted, IFRS/GAAP), source sha256, locator (page/timestamp), first_seen, extractor version. Append-only, so restatements are new rows (D-001).
- **guidance**: metric, target period, low/high, date given, source → matched later to delivered facts (say/do).
- **events**: insider deals, buybacks, coverage changes, auditor/CFO changes, index news, short positions.
- **scores** (per company, per as-of date, per lens), **call_log** (every rating change), **job_runs**, **llm_ledger**, **validation_flags**.
- Point-in-time: every read at date t carries the filter `first_seen <= t`. The 3-year backfill uses the original publication time as first_seen (from filing timestamps or press-release dates), and marks it as *reconstructed* vs *observed live*, since only live-observed periods count toward the conviction gate.

## Components (`src/blindspot/`)
| Module | Job | Notes |
|---|---|---|
| `sources/feed` | prices, volumes, mcap, FX, estimates, analyst counts | one adapter per candidate feed in Phase 1, keep one |
| `sources/edgar`, `sources/esef` | filings, XBRL company facts | free, structured; backbone for validation |
| `sources/ibkr` | contract resolution, shortable shares, borrow fee | ib_async, read-only, weekly cache; outage → use cache + flag |
| `sources/ir` | IR map (YAML, human-reviewable) + crawlers | platform adapters first (e.g. Q4, Notified/GlobeNewswire, Cision, EQS, MFN, Euronext/Modular Finance), generic fallback |
| `extract` | classify, extract, validate | page-targeted: text search locates sections, only those pages go to the LLM |
| `normalize` | calendarise periods, FX, adjusted-vs-reported gap | half-year reporters first-class |
| `calls` | transcripts, audio, diarisation, call deltas | local Whisper on the Mac, zero API cost |
| `signals` | 3 lenses + say/do, market, credit, red flags, costs | deterministic, unit-tested |
| `engine` | states, gate, hysteresis, pre-event probabilities | reads call_log |
| `memo`, `digest` | prose from stored facts only | fact IDs cited; digest renders refs like [H1-26 report p.12] |
| `budget`, `llm` | ledger + guard before every call | prompt caching, Batch API for backfill |
| `jobs` | idempotent runner, retries, structured JSON logs, failure email | |

## Daily schedule (launchd, Europe/Zurich)
06:30 feed + EDGAR (US evening prints) → 07:05–07:45 IR/RNS sweep for European 07:00 releases → extract → signals → engine → memos for rating changes → 07:55 digest → 08:00 send. A failed step never blocks the digest: the digest goes out with what succeeded plus a health line, and a separate failure alert email.

## Cost shape
LLM spend scales with *new documents*, not with the number of companies: about 5–15 documents/day normally, 50–150/day in reporting weeks. Extraction runs on the cheap model with page targeting and prompt caching; memos (strong model) only on rating changes and the Monday ranking. Transcription is local. Expected steady state is well inside $150/month. The backfill is the big one-off: estimated in Phase 3 from actual page counts before running. The feed subscription is the other fixed cost (Phase 1).

## Deliberate non-features (v1)
No order placement · no portfolio/P&L tracking · no logins or paywalled sources · no web UI (data-health view = CLI report + HTML file).
