# Phase 0 + Phase 1 report: France, free sources

_2026-11-28. Scope changed during the session (D-009, D-010, D-016): France only (Euronext Paris + Euronext Growth Paris), long only, free data only, LLM via your Claude subscription, starting with 15 names._

## Phase 0: scaffold

**What works**
- Repo, `uv` project (Python 3.12), `config.yaml` with every SPEC threshold and the D-006 defaults, `.env.example`, git-ignored `data/` and `.env`.
- DuckDB schema: companies, documents and sightings (content-addressed SHA-256 store), append-only `facts` with provenance and first-seen times, `job_runs`, `spend_ledger`.
- Idempotent job runner (skip done, retry transient, fail fast on permanent errors).
- Budget guard: API mode enforces the 80% and 100% rules; subscription mode enforces a daily cap on automated calls (400 daily-run, 300 background). Every LLM call is logged with its API-equivalent cost.
- LLM layer with two backends behind one `llm.call()`: `claude -p` on your subscription (default) and the pay-per-token API (off).
- Tests: 24 passing (`scripts/run pytest`); ruff clean.

**Open**
- Subscription LLM path verified live after `claude auth login`: correct model (Haiku 5.5), ~2.4k tokens per small call after stripping the CLI context (D-017).
- `CONTACT_EMAIL` is not set in `.env`, so the crawler user agent carries no email (SPEC §3.1 wants one). I didn't use your account email without asking.

## Phase 1: source test (France)

**Universe (ESMA FIRDS):** 518 active French ordinary shares with an LEI: 284 on Euronext Paris, 234 on Euronext Growth Paris. This is the starting list for Phase 2; market cap and liquidity filters come once we have prices.

**Test sample:** 60 names drawn at random from those 518 (seed 20261128; 27 Paris, 33 Growth). Random means some large caps are in it (Safran, Dassault Aviation), which is fine for a coverage test.

| Source | What it gives | Coverage | Notes |
|---|---|---|---|
| **DILA / AMF regulated-information feed** (last 35 days) | Every regulated filing with ISIN, LEI, timestamp, type, PDF | 413/518 issuers filed something (80%); sample 50/60 | Paris 243/284, Growth 170/234. The event trigger and document source for France. |
| ↳ monthly share-count filing (code 006000) | Shares outstanding + voting rights | 222/518 in 35 days (43%); sample 33/60 | Issuers file only when the count changes, so a gap ≠ missing data. Fallback: annual report / IR site. PDFs are text-based and readable; layouts vary → cheap-model extraction + Python check (capital ÷ nominal). |
| **filings.xbrl.org (ESEF)** | Audited annual numbers in XBRL | 22/60 have any filing; 17/60 have FY2025 | **Paris 20/27, Growth 2/33.** ESEF only applies to regulated markets, so Euronext Growth names have no XBRL to cross-check. When a filing exists: revenue 17/22, net income/equity/cash 22/22, op. cash flow 20/22, shares issued 5/22. |
| **IBKR** via the Claude connector (15 names) | Tradability, daily bars | **15/15 on SBF; 14/15 with 3 months of bars** | 15-min delayed via SMART (no Euronext real-time permission, not needed). Safe Orthopaedics: no bars. Liquidity ≥ €150k/day: 7/15 (`data/phase1/ibkr_connector_fr.csv`). D-018. |
| **Koyfin** (your session) | Transcripts, estimates | Free plan: transcripts and most estimates locked ("Upgrade to Plus") | Terms allow automation only at human pace (D-014). |
| **LLM via your Claude subscription** | Extraction, memos | **Works**: share-count excerpt classified and copied exactly | Haiku 5.5, ~2.4k tokens per call (D-017). |

**Requests made:** about 300 HTTP requests in total, all at ≤ 1 per 3 s per site, robots.txt honoured. Three slips, all caught and corrected: about 8 test calls to the info-financiere API and 2 PDF downloads from a robots-disallowed host before I'd read their full robots.txt (D-015); 1 Euronext list download before reading its terms (D-011). All of those files were deleted.

**Phase 4 implication:** the SPEC target "≥ 98% agreement with XBRL where XBRL exists" only applies to Euronext Paris names. Growth names are validated with accounting identities and against their own published reports instead.

**Recommendation:** no single free "feed" exists for France, and none is needed at 15 names. The stack is: FIRDS (universe) + DILA (filings and triggers, filtered to our names) + IR sites (primary documents and backfill) + ESEF (cross-check for Paris names) + IBKR (tradability and prices, if your market data allows). Gaps: price history (decision below) and analyst counts (from IR pages and call participants, Phase 3/5).

## Price history (decided: IBKR, D-018)

You chose IBKR; it now works through the official IBKR connector. The original options table:

| Option | Cost | History | Terms | Verdict |
|---|---|---|---|---|
| **IBKR historical bars** via TWS API (your account) | Free if your account's market data covers Euronext; otherwise a Euronext subscription (price to check in Client Portal) | Years | Your own broker data, personal use | **Recommended.** Test ready: `scripts/run python -m blindspot.phase1.ibkr_test` |
| **Euronext MiFID trades file** (marketdata.euronext.com) | Free | Previous trading day only | Free, unrestricted except redistribution; automation not addressed | Good free backup going forward (60-day liquidity after ~3 months), no backfill |
| Euronext website (live.euronext.com) | Free | Years | Terms prohibit robots and building databases | **Not used** (D-011) |
| Yahoo Finance (yfinance) | Free | Years | Terms prohibit automated use | Not recommended |
| Stooq | Free | Years | robots.txt disallows all crawlers; API key now required | Not used |
| FMP / EODHD / Finnhub free tiers | Free | Limited | Free tiers are US-only or 20 calls/day | Not viable for France |

## Analyst coverage (the "≤ 3 analysts" filter)

No free source gives French small-cap analyst counts. Triangulation falls to SPEC sources (ii) IR "analyst coverage" pages and (iii) firms on recent calls, both Phase 3/5. One France-specific issue: many French small caps pay for "sponsored research" (often tied to a liquidity contract). Under SPEC §2 sponsored research does not count, but IR pages rarely label it. I'll record each broker and flag likely-sponsored ones for your review rather than guess.
