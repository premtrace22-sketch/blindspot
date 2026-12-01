# Decisions

One entry per design choice. Format: date · decision · why · alternatives rejected.

---

### D-001 · 2026-11-28 · Facts are an append-only long table
**Decision:** Every extracted or fetched number is one row in `facts` (company, metric, period, value, unit, currency, basis, source_doc_sha256, locator, first_seen, extractor_version). Corrections and restatements add rows; nothing is updated in place.
**Why:** Point-in-time correctness becomes one filter (`first_seen <= t`), provenance is on the row itself, and restatements stay visible (a restatement is itself a red-flag signal).
**Rejected:** Wide per-statement tables (lose history on overwrite, need many schemas to migrate).

### D-002 · 2026-11-28 · One DuckDB file, one writer process
**Decision:** A single DuckDB database; jobs run sequentially in one process.
**Why:** About 100–150 companies and roughly 10–20k documents fits comfortably. DuckDB allows only one writer, and sequential jobs are simpler to make idempotent and resumable. The crawl is bounded by politeness limits (1 req/3 s/domain), not CPU, so concurrency happens *across domains* inside one async process.
**Rejected:** Postgres (a server to run and back up, no benefit at this scale).

### D-003 · 2026-11-28 · Raw documents stored by SHA-256 on disk
**Decision:** `data/raw/ab/cd/<sha256>.<ext>`. The DB holds the URL→hash mapping with first_seen / last_seen.
**Why:** Deduplicates re-published files for free, makes "has this changed?" a hash compare, and makes every fact traceable to exact bytes.

### D-004 · 2026-11-28 · Jobs keyed by (job, entity, as_of)
**Decision:** Each unit of work has a deterministic key and a status row in `job_runs`. A re-run skips keys already done; a crash resumes where it stopped.
**Why:** SPEC §9 (idempotent, resumable), and the backfill needs to survive budget pauses.

### D-005 · 2026-11-28 · LLM calls only through one wrapper that checks the budget first
**Decision:** `llm.call(task, priority, …)` reads the month-to-date spend from the ledger *before* every call and refuses to run if the call's priority isn't allowed at the current spend level (≥ 80% → urgent only; ≥ 100% → daily run on the cheap model only). Every call logs tokens and cost.
**Why:** SPEC §7. A guard that runs before the call is the only kind that actually caps spend.

### D-006 · 2026-11-28 · Investment-logic defaults approved by user
User replied "Defaults OK" to the 11 questions from the first session. Recorded as:
- **Budget:** the market-data feed counts inside the $200/month all-in budget (conservative reading of Q1; no explicit default was offered, re-confirm when quoting feed prices).
- **Coverage conflicts:** analyst count = max credible independent count across feed / IR page / call participants; all unknown → flag, bench only.
- **Domicile:** US primary listings domiciled in Israel / Canada / Europe (10-K or 20-F) are in; China/HK-domiciled are out.
- **Concentration:** ≤ 15 watchlist names per GICS sector, ≤ 12 per European country.
- **Return measure:** 12-month horizon, net of round-trip costs, local currency; CHF FX only as a cost.
- **Long ladder (expected return):** Candidate ≥ 20%, Starter ≥ 25%, Buy ≥ 30%, Exit when remaining upside < 10%. Hysteresis margin 5 score points. Lens floors: Watch 60, Candidate 70, Starter 75.
- **Sizing:** Starter 25% of €25k; Buy 50–100% by conviction; Short ≤ 50% of €25k; always ≤ 20% of one day's traded value.
- **Shorts:** mcap ≥ $/€300m, median traded value ≥ $/€500k, free float ≥ 30%; squeeze flag when short interest > 15% of float or days-to-cover > 5.
- **Pre-event baseline:** vs implied H2/Q4 requirement to hit FY guidance, using own historical seasonality; no guidance → tracked trajectory + consensus if any.
- **ROIC hurdle:** fixed per currency, 9% EUR/CHF/Nordic, 10% USD/GBP.
All live in `config.yaml`; changing any of them needs the user's OK (SPEC §0).
Still open: Q2 (IBKR account type, API enabled, market-data subscriptions).

### D-007 · 2026-11-28 · Models: Haiku 5.5 for extraction, Opus 5.5 for memos
**Decision:** `claude-haiku-5-5` ($0.10 in / $0.50 out per MTok for prompts ≤ 100K; $0.50 / $2.50 beyond) for classification and extraction; `claude-opus-5-5` ($4 / $20, cache reads $0.20) for decision memos. Batch API = 50% off. Prices live in `config.yaml` and the ledger computes cost from the API's own usage fields.
**Why:** Haiku 5.5 is cheap enough that extraction cost is dominated by how many pages we send, which page-targeting controls. Opus 5.5 is the current strong model; memo volume is small (rating changes + Monday ranking). Haiku's price step above 100K-token prompts is another reason to send reports page-targeted.
**Rejected:** Sonnet 5.5 for memos ($2/$10): cheaper, but memos are low-volume and the quality matters most there. Easy to switch in config if spend is tight.

### D-008 · 2026-11-28 · uv installed via `pip --user`; Python 3.12 managed by uv
The Mac had only the system Python 3.9 and no Homebrew. uv came from PyPI (`pip3 install --user uv`, lives in `~/Library/Python/3.9/bin`) and installed CPython 3.12.16 itself. The project pins Python 3.12 in `.python-version`. Docker image later uses the official uv base image.

### D-009 · 2026-11-28 · Free to start: Claude subscription instead of the API, free data only
User asked to start without paying: LLM work runs on their Claude subscription, no paid feed for now (Koyfin maybe later, their call).
**Decision:** LLM calls go through `claude -p` (Claude Code headless, `--output-format json --json-schema`, no tools, no settings, empty working directory, clean environment). Same `llm.call()` interface; the API backend stays as a config switch. The budget guard runs in "subscription mode": $0 cost, but a daily cap on automated calls (400 daily-run, 300 background) so the pipeline leaves room for the user's own Claude use. Each ledger row keeps the API-equivalent cost (`notional_usd`) the CLI reports, so we know what the API would have cost.
**Trade-offs:** subscription usage limits (5-hour and weekly windows) cap throughput, so a large backfill may take days; no Batch API; no explicit prompt caching control. Fine for France-only scale.
**Koyfin note:** SPEC §3 forbids scraping logged-in services. If the user subscribes, the compliant route is manual CSV exports dropped into a folder for ingestion, not automation.
**SPEC change (user-requested):** §3.3 "one paid market-data feed" is replaced by free official sources until further notice.

### D-010 · 2026-11-28 · Scope: France only, long only
User request (three messages): Europe only, then long only / no shorts, then France only.
**Decision:** `universe.active_markets: [FR]` (Euronext Paris XPAR + Euronext Growth Paris ALXP), `universe.long_only: true`. Short-side states, borrow checks and short thresholds stay in config/design but are inactive. IBKR is needed only for contract resolution (no shortable-shares/borrow checks). The per-country cap (12) is meaningless with one country and is set to null; the sector cap (15) still applies.
**Open:** whether the watchlist stays at 100 names (SPEC) with France alone; decide on Phase 2 counts.

### D-011 · 2026-11-28 · Euronext website is not crawled
**Why:** robots.txt allows generic crawlers, but Euronext's website terms of use prohibit "spiders, robots ... or other devices" and "systematic retrieval to create ... databases" without written permission (SPEC §0: ask before crawling a site whose terms disallow it). Its robots.txt also blocks AI crawlers from `/product/`. One probe download of the equity list was made before the terms were read; the file was deleted.
**Instead:** instrument list from ESMA FIRDS (official, built for automated download). Euronext's MiFID "trades file" on marketdata.euronext.com has separate, permissive terms (free, unrestricted except redistribution) but covers only the current/previous trading day: usable to build a price/volume history going forward, not for backfill. Price history is the open gap (Phase 1 report).

### D-012 · 2026-11-28 · macOS hides uv's editable-install `.pth` file
The project folder carries the macOS "hidden" flag onto new files, and Python 3.12 skips hidden `.pth` files, so `import blindspot` failed outside pytest. Fix: `scripts/run <cmd>` syncs, clears the flag on the `.pth`, then runs with `uv run --no-sync`. Pytest is unaffected because `pythonpath = ["src"]` is set in pyproject.

### D-013 · 2026-11-28 · French official sources adopted (all free, open licence or public registers)
- **ESMA FIRDS** (registers.esma.europa.eu, Solr API): universe of instruments by MIC, ISIN, LEI, CFI, status.
- **info-financiere.gouv.fr** (DILA, the French OAM; Licence Ouverte 2.0; 10k calls/IP/day; robots allow `/api/`): every regulated filing by French issuers with ISIN, LEI, timestamp, type code and PDF. Covers annual/half-year reports, quarterly info, the monthly "total voting rights and capital" filing (= shares outstanding), own-share transactions, liquidity contracts, inside information. This is the France event trigger and the regulatory document backbone.
- **filings.xbrl.org** (XBRL International; no robots restrictions): ESEF annual reports as xBRL-JSON, used to cross-check extracted numbers.
- **AMF BDIF** (PDMR dealings, threshold crossings): public, but no documented API; to be assessed in Phase 3.

### D-014 · 2026-11-28 · Koyfin transcripts: no login automation
User offered Koyfin credentials so transcripts could be pulled with a browser. Declined: Claude does not enter passwords for the user, SPEC §3.1 excludes scraping logged-in services (Koyfin named), and Koyfin's terms likely forbid automated extraction.
**Instead (Phase 5):** (1) IR webcast replays transcribed locally (SPEC §3.5); (2) if the user subscribes, any transcripts they download themselves go in `data/inbox/transcripts/` and are ingested from there, with provenance "user-supplied, Koyfin".
**Update (same day):** user asked again to scrape Koyfin. Agreed scope: once the user has a subscription and signs in themselves in the built-in browser, Claude may read specific Koyfin pages on request (ad hoc, like a person would) and store them with provenance "Koyfin, user session". A scheduled Koyfin crawler is built only if Koyfin's terms (to be read from inside the logged-in app) allow automated access; no bot-detection workarounds. Pending SPEC §3.1 change until then.

### D-015 · 2026-11-28 · French regulated info via DILA bulk batches, not the info-financiere API
info-financiere.gouv.fr's robots.txt disallows `/api/` for generic crawlers (the robots checker caught it on the first full run; about 8 manual probe calls had been made before the full robots.txt was read). Its PDF host fr.ftp.opendatasoft.com disallows all crawlers (2 probe PDFs fetched, then deleted).
**Decision:** use DILA's official bulk distribution of the same AMF feed, `echanges.dila.gouv.fr/OPENDATA/AMF/amf-gz_DDMMYYYY_HHMM.tar.gz` (several batches/day; metadata XML + the filed PDF; no robots restrictions; Licence Ouverte 2.0). Batches are cached under `data/cache/dila/` and reused for the backfill. `sources/infofi.py` stays only for its type-code map.
**Update 2 (same day), after reading Koyfin's terms in the user's session:** the terms prohibit bots/scrapers/scripts "in a manner exceeding reasonable human usage levels" and require non-commercial use; Morningstar-sourced data may not be copied or redistributed. So a Koyfin adapter is allowed only at human pace: one page at a time, ≥ 20 s between page loads, a small daily cap, triggered by events (a print, a transcript for a watchlist name), never a bulk sweep, nothing redistributed. **Finding:** the user's Koyfin account is on the free plan; transcript search and most estimates show "Upgrade to Plus". Nothing transcript-related can be pulled until the user upgrades (their decision). Koyfin does list French small caps (e.g. Wavestone on ENXTPA).

### D-016 · 2026-11-28 · Start with 15 names, keep data small
User: "start the tool with only 15 names, I don't want to use a lot of data at the beginning."
**Decision:** watchlist 15 (SPEC: 100), bench 10 (SPEC: 50; proposal). DILA batches cover all French issuers (~1 GB per 35 days), so the daily job downloads that day's batches (~25–30 MB), keeps metadata and documents only for watchlist and bench ISINs, and discards the rest. No DILA backfill; the 3-year history for the 15 names comes from their IR sites and ESEF. The 962 MB Phase 1 test cache was deleted after the results were saved.

### D-017 · 2026-11-28 · Headless CLI calls stripped to the minimum
First live subscription call (after `claude auth login`) worked but showed two problems: (1) in CLI 2.1.138 the alias `haiku` ran **Haiku 4.5**, not 5.5; (2) each call carried ~83–100k tokens of the CLI's own context (the user's MCP servers and plugins) plus a background helper call on another model.
**Fix:** full model IDs in `llm.claude_cli.model_alias`; `--strict-mcp-config --mcp-config '{"mcpServers":{}}' --disable-slash-commands`; `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`; and the backend now raises if the CLI's `modelUsage` shows a model other than the one requested. Result: a share-count classification costs ~2.4k tokens (API-equivalent $0.00028) instead of ~167k ($0.12), so subscription quota goes much further.

### D-018 · 2026-11-28 · Prices via the official IBKR connector (Claude), screen via ESMA FITRS
User chose IBKR for price history; no TWS/IB Gateway is installed, so the user connected the official Interactive Brokers connector for Claude instead.
**Findings:** ISIN search resolves French shares to SBF (Euronext Paris) contracts. The account has no Euronext real-time permission ("No market data permissions" when forcing exchange=SBF), but SMART routing returns **15-minute-delayed** daily/weekly OHLCV, which is all we need (daily closes and volumes). Test on 15 sample names: 15/15 contracts on SBF, 14/15 returned 3 months of bars (Safe Orthopaedics returned none; check listing status).
**Rules:** market-data tools only (`search_contracts`, `get_price_history`, `get_price_snapshot`, screener read tools). Never the account, order, alert or watchlist-writing tools. No order code anywhere (SPEC §6).
**Open:** connector tools are available to Claude in a session; whether the unattended daily run can call them is unverified (Phase 8). Fallbacks: Euronext daily trades file, or IB Gateway + `sources/ibkr.py`.
**Screen (Phase 2):** to keep data small, liquidity screening of all 518 shares uses ESMA FITRS (official MiFID transparency data: average daily turnover per ISIN), and IBKR prices only for shortlisted names.

### D-019 · 2026-11-28 · Phase 2 selection preferences (user answers)
- Market cap **€50m–1bn** (SPEC: €100m–3bn). Liquidity floor **€75k/day** median 60-day traded value (SPEC: €150k); the 20%-of-a-day position cap still applies, so a full €25k ticket needs about €125k/day and thinner names get smaller positions.
- Euronext Growth: **no cap** (both segments on merit).
- Style: **best lens, mixed** (SPEC).
- **No restriction** on loss-makers, free float, entry leverage or sectors beyond the SPEC exclusions. These still feed the scores (credit lens, red flags), just not as hard filters.
SPEC thresholds changed at the user's explicit request.

### D-020 · 2026-11-28 · Data and Python environment live outside iCloud
`~/Documents` is synced by iCloud Drive (Desktop & Documents). iCloud kept re-flagging the venv's `.pth` file as hidden (Python then can't import the project), and a DuckDB file plus raw store inside a synced folder risks corruption on upload/eviction.
**Decision:** code stays in `~/Documents/blind stocks` (small, fine to sync); the venv is `~/blindspot-local/venv` (`UV_PROJECT_ENVIRONMENT`, set by `scripts/run`) and all data is `~/blindspot-local/data` (config `paths`, `~` expanded). Old in-folder `data/` and `.venv` were copied, verified identical and removed.

### D-021 · 2026-11-28 · Phase 2 ranks on simple event signals, not accounting
User: "don't do accounting fixing for now ... we are more interested in simple factors like guidance increase and stock price flat". The ESEF pre-score (D-019 era) stays as a tie-breaker only; no further accounting refinement.
**Signals (user-chosen), 1-month lookback, "flat" = within ±2% since the day before the news:**
- guidance raised and price flat (3 pts), guidance raised (1 pt), sales acceleration (2 pts), buyback (1 pt), insider buying (pending, D-022).
**How:** DILA filings for the 58 candidates only (batches deleted after filtering); own-share filings (AMF 013) = active buyback, no LLM; releases classified by Haiku 5.5 on the subscription with `prompts/release_classify.v1.md`; the LLM copies figures and quotes as written, Python parses and decides. Price reaction from IBKR daily closes for the names with a raise. Ranking: points, then pre-score.

### D-022 · 2026-11-28 · Insider buying: no documented AMF feed yet
PDMR dealing declarations (MAR art. 19) are filed by individuals to the AMF and published on BDIF, not in the DILA issuer feed. BDIF has no documented API; probing its internal endpoint was blocked as unauthorized access and not pursued. Options for the user: (a) ask the AMF whether automated access to BDIF declarations is permitted; (b) read declarations by hand on BDIF for the 15 names; (c) leave the signal off for now.

### D-023 · 2026-11-28 · Coverage check via web search, signal names first
For the 9 names with a signal, analyst counts were taken from web search over aggregator consensus pages and company IR pages, applying D-006 (highest credible count; sponsored excluded; > 12 months stale excluded). 4 pass (Infotel, Neurones, Jacquet Metals, Semco), Aubay is borderline (3–12 depending on source) and fails on the max rule, 4 fail clearly. Secondary sources: to be confirmed from IR pages and call participants. The ranking now puts coverage-pass names first, then unchecked, then fails.

### D-024 · 2026-11-28 · Strategy v1: Quality-Value watchlist, event-timed entries, fast exits
User shared Indépendance AM France Small & Mid's Oct 2026 report and asked for a "smarter and more nimble" strategy, borrowing from their process as I see fit. Their published method is "Quality Value" (profitable growing companies at low valuations, median P/E 9.4, P/B 1.5) with a 4–5 year median holding and most money in €1–10bn names; thresholds, sizing and sell rules are not disclosed.
**Decision:** see `docs/STRATEGY.md`. QV gate on reported figures (NI > 0, ROE ≥ 10%, P/E ≤ 20, ranked by earnings yield + ROE) decides the watchlist; dated positive events with < +2% price reaction trigger entries; exits on negative release, re-rating (P/E ≥ 15 or +25%), 120-day time stop, −15% stop. Fund holdings are an information flag only. All in `config.yaml` → `strategy`.
**Why:** keeps the user's simple-factor approach (D-021) but stops it from chasing events in expensive or unprofitable names; the edge vs a large QV fund is size (sub-€500m), speed (same-day reaction) and turnover (exit on re-rating instead of holding for years).
**Effect on Phase 2:** 58 → 22 eligible (9 QV pass, 13 QV pending); Jacquet Metals drops (ROE 1.6%, P/E 43). Coverage checks now needed for ~20 names, not 49.

### D-025 · 2026-11-28 · Strategy v2 draft: structural edges, not simple news
User: "take risks ... despite it's not covered, likely all public info is somehow priced. So we should be smarter than that."
**Draft decision (`docs/STRATEGY.md` v2):** five edge engines ranked by edge × data availability: (A) control & intent (threshold crossings, declarations of intent, tender offers), (B) capital structure / special situations (user's credit expertise), (C) forced flows, (D) low-attention news, (E) management's private expectations. Quality-Value becomes a lens, not a gate (D-024 gate softened); ideas are sized on scenario asymmetry; 8–12 live positions.
**Evidence it's worth it:** in one month the candidates' AMF filings already contained 31 threshold-crossing notices (several with declarations of intent: Boiron, DBV, Ubisoft, Inventiva), a completed takeover with reopened offer (Fnac Darty / EP Group, 69.3%) and an offer document (Voyageurs du Monde).
**Pending user OK:** sizing change (Starter 25% → 50%, downside-protected special situations up to 100% at entry). Not applied to config until approved.

### D-026 · 2026-11-28 · Rethink after user Q&A: a situation-finder that briefs the user
User answers: objective **high absolute return** (accepts 30%+ drawdowns, concentrated); capital **€100–150k** (5–8 positions at €15–25k); role **tool shortlists, user decides**; engines **control & intent, special situations, forced flows, low-attention news** (all four); sizing **approved** (Starter 50%, Buy 100%, downside-protected special situation 100% at entry), replacing D-006 sizing; liquidity **exit within 5 days**: position ≤ 1× median daily traded value (20% participation), replacing "≤ 20% of one day"; market-cap floor **€20m for special situations** (core book stays €50m).
**Consequences (rethink):** the product is a daily shortlist of situations with a short brief each (what happened, why it may be mispriced, scenario/asymmetry, what to check), not automated ratings. The fixed 15-name watchlist becomes the "patient" QV book; situations come from the whole liquid French market. Analyst coverage becomes a scoring factor (fewer analysts = better) rather than a hard filter for engines A–C, since complexity is the edge there (proposed, see below).
**Backtest (user-chosen):** event study on the liquid French names, Sep–Nov 2026, forward returns at 5/20/40 trading days vs a small-cap benchmark. One quarter tests the machinery and gives first evidence per event type; it cannot prove an edge (small sample, one market regime). Known look-ahead: today's liquidity list and today's coverage counts are used for the universe.

### D-027 · 2026-11-29 · France only, small universe first (reaffirmed)
User: "dont do US for now. ONLY FRANCE ... I first want to have something that works on a small universe." The US playbooks research agent was stopped and any partial memo removed. Europe/US come only after the France process works end to end. All overnight work (backtest, detectors, research on French special situations, costs) stays on French listed companies.

### D-028 · 2026-11-29 · Short-lived DuckDB sessions with lock retry
DuckDB allows one writer per file (D-002). The backtest collector held its connection for the whole run, so the classifier could not log LLM spend and crashed. `db.connect()` now retries on lock for up to 120 s and `db.session()` opens/closes around one unit of work (one batch, one LLM call). Long jobs must use sessions so several jobs can run side by side.

### D-029 · 2026-11-29 · IBKR history is not adjusted for corporate actions
The price agents found unadjusted jumps (Eramet 33.6 → 18.8 around a rights issue; Compagnie de l'Odet 1290 → 962). Earlier "Eramet −53% collapse" in the Phase 2 report was this artefact and has been corrected. Event-study windows containing a one-day move above 30% are excluded and labelled, not read as returns. Proper fix later: request `include_corporate_actions` from IBKR and back-adjust.

### D-030 · 2026-11-29 · Backtest throughput: parallel classification, call cap 900 for tonight
Classification runs 3 calls in parallel (`llm.claude_cli.parallel_calls`), and the DB is held only for the budget check and ledger write (`llm.call_with_sessions`). The daily background cap was raised from 300 to 900 to cover the user-approved Q3 backtest (~600 calls); return it to 300 after the backtest.
Benchmark for the event study: CAC Mid 60 index (IBKR contract 103518472). IBKR's search lists a CAC Mid & Small index but does not return its contract, so mid caps stand in for small caps; small-cap abnormal returns are therefore approximate.

### D-031 · 2026-11-29 · Source hierarchy (user): transcripts, IR material, official reports
User: "the best info is always: transcripts, investor relation info, and official reports from company." Order of trust and build: (1) AMF regulated filings (flowing), (2) company IR sites (decks, coverage pages, calendars; Phase 3 IR map, shortlisted names first), (3) call transcripts: French small caps rarely publish them, so public webcast/analyst-meeting replays are transcribed locally (SPEC §3.5); Koyfin transcripts only if the user upgrades (free plan has none, D-014). Aggregators and social media are secondary signals at most.

### D-032 · 2026-11-29 · Classifier v3: orders and milestones; FR/EN dedupe; schema bug normalised
Promotional "other" releases hid real catalysts (e.g. firm orders large vs market cap). Prompt v3 adds `contract_or_order` (customer, amount, duration, firmness as written) and `product_or_regulatory_milestone`; "other" records from v2 were re-read with v3. A formatting slip left the new labels out of the pydantic enum for the v3 run, so the model filled the order fields but labelled them "other"; `load_events()` now maps "other + order amount" to `contract_or_order` in Python (no re-read needed). FR/EN duplicates are deduplicated on (issuer, publication minute). The temporary cap was 1,150 calls today; 195 late-November filings remain unclassified until tomorrow's allowance (cap back to 300 after that).

### D-033 · 2026-11-29 · Strategy v3 from the Q3 backtest and French research
Event study on 607 classified filings (145 liquid French names, Sep–Nov 2026) vs a random-day control: guidance raises are priced on day 0–1 (no drift); capital increases keep falling (−10.6% vs control over 20 days, −16% over 40); serial promotional issuers lag (−3%/20d); threshold crossings drift +3.3% on days 2–5; takeover offers +8.5% over days 2–40 (n=6); large orders +3–4%/20d (unproven). Detectors re-weighted accordingly: offers/control = A, crossings/orders = B, capital raises/promotional issuers = W (warnings), quiet upgrades = C (monitor). `docs/STRATEGY.md` v3 and `docs/PROCESS.md` written. First Analyst/Red-team run on four live situations (Belgrano, Pierre et Vacances, Lumibird, Oeneo): all "needs more work"; P&V and Lumibird fail the cost hurdle on Python EV; the red team corrected a research-memo error on Belgrano's partial-offer arithmetic.

### D-034 · 2026-11-29 · Claude CLI updated to 2.1.332
Opus 5.5 briefs failed on CLI 2.1.138 ("version 2.1.280 or newer is required"). `claude update` installed 2.1.197 (npm tag lag), then `npm install -g @anthropic-ai/claude-code@2.1.332` (current `latest` tag). Auth status unchanged (logged in). Note: `claude auth status` now reports subscription type "pro" (it reported "max" on 2026-11-28); the call caps in config may need lowering if the plan changed.

### D-035 · 2026-11-29 · Morning run = scheduled Claude task; prices via the IBKR connector
The IBKR connector only works inside Claude sessions, so the unattended run is a scheduled Claude task (`blindspot-morning-run`, weekdays, cron 06:35 London ≈ 07:42 Zurich after the scheduler's load-balancing delay; the Mac's clock is on London time). It runs `blindspot.daily --no-briefs` (collect 3 days of AMF filings → Haiku classification on the daily allowance → detectors → digest), refreshes closes for A/B situations with read-only `get_price_snapshot` into `daily/prices_latest.csv`, reruns the detectors, writes Analyst/Red-team briefs (Opus) and the digest `docs/digest/<date>.md`. No IB Gateway needed; no new data source. Saved in Bypass permissions mode (this session's mode); its prompt forbids orders, emails, logins and code changes, and limits IBKR to read-only tools. Runs only while the Claude app is open (otherwise on next launch).
Digest is a file, not an email: sending email on the user's behalf needs the user's explicit OK and no mail settings exist.

### D-036 · 2026-11-29 · Detector fixes from the full-quarter board
Offers whose latest filing reports results/closing are marked closed (C); partial buyback offers (OPRA / "rachat", e.g. Unify Group, Belgrano) are labelled as such and never treated as arbitrage spreads; holders at ≥ 90% are "squeeze-out threshold reached" (B), 80–90% by anyone but an asset manager is A; situations are deduplicated by (issuer, type, date). The remaining 195 late-November filings were classified on the daily allowance (755 events for the quarter).

### D-037 · 2026-11-30 · Universe widened to the D-026 liquidity rule: 224 French listings
The daily run still used the 145-name list from the old €75k/day floor, although D-026 allows a position of one day's traded value (a €12.5k starter needs ~€12.5k/day). The IBKR screener added 106 listings averaging $20k–85k/day (≈ €10–15k median value). Matched to FIRDS: 224 French listings (186 core, 38 holding/property companies kept but tagged "special situations only", e.g. Belgrano). Banks, insurers, shells and non-French ISINs dropped. `universe/fr.csv` feeds the collector; the last month of filings was collected for the 81 new names (`seed_new`) so the board has their history.

### D-038 · 2026-11-30 · Live board with memory
`situations/board.py` merges situations from backtest, seed and daily runs into `data/board.csv` and `docs/BOARD.md`, keyed by (issuer, type): first seen, last event, days open, price change since first seen, latest brief, status open/closed/expired (TTL by type: offers 90d, control creep 120d, generic crossings 10d, orders 40d). The digest shows the open board, not only the last 3 days. Detector noise removed: threshold crossings by investment banks (hedging/stock lending) are ignored; offers whose parsed price is implausible vs the market are flagged "terms unclear" instead of scored.

### D-039 · 2026-11-30 · Deep-dive dossiers for briefs
`situations/dossier.py` assembles, per company, the decisive passages from the FULL text of its AMF filings in the raw store (offer documents, independent expert reports, threshold notices, recent inside information, results): keyword windows around offer price, expert range, valuation methods, stakes, intentions, conditions, timetable; FR/EN duplicates collapsed; ≤ 24k characters. Analyst prompt v2 cites the document for each figure. Briefs on board situations now come with this dossier.

### D-040 · 2026-11-30 · Red-team verdict is about the trade; Python gate for "actionable"
The Clariane deep-dive returned "pass_to_investor" while agreeing the opportunity was priced and the Analyst concluded "avoid": the model read the verdict as "the write-up is fit to show". Red-team prompt v2 defines the verdict on the trade (pass only if expected return ≥ ~5% after costs and upside > downside; "reject" when the Analyst itself says avoid). Independently, the digest lists a brief as actionable only if the red team passes it AND Python's expected return ≥ 5% AND asymmetry > 1. Deep-dive CLI timeout raised to 20 minutes.

### D-041 · 2026-11-30 · First scheduled run stalled on a full disk; FX via ECB; disk warning
The 30 Nov 06:55 run lasted ~1.5 h and wrote nothing: the Mac had ~4 GB free (98% full), so macOS kept offloading/re-downloading iCloud files and I/O crawled; it also competed with the overnight seed download. Run by hand at 09:10 the same chain took 4 seconds. Project footprint is ~1.2 GB (raw filings 812 MB, venv 138 MB, uv cache ~230 MB after prune); the rest of the disk is the user's own data. The digest now shows free disk space and a warning below 5 GB.
Orders in foreign currency were sized as euros (Valneva $53m read as €53m; the red team caught it). Amounts now carry their currency and are converted at the ECB euro reference rate (free official API, cached daily in `data/fx_<date>.csv`).
The new-names seed completed: 91 filings classified for the 81 added issuers (Belgrano etc. now on the board).

### D-042 · 2026-11-30 · Out-of-sample test on Jun–Aug 2026; bank filter fix; threshold evidence re-cut
One quarter of evidence (Q3) is not enough to trade on. The same pipeline is being run on the previous quarter (AMF filings 1 Jun–31 Aug 2026, same 151 liquid names, `data/backtest_q2`) and compared with `blindspot.backtest.compare` (per quarter and pooled, "excess" = abnormal return vs CAC Mid 60 minus random days in the same stocks, two-sample t-stat; written to `docs/research/out_of_sample.md`). Prices: one read-only `get_price_history` call per stock (140 daily bars, May–Nov), saved verbatim as JSON by four Sonnet sub-agents and converted by Python (`backtest/prices_json.py`), which checks array lengths and date order and cross-checks every overlapping close against the independent Q3 fetch; a contract with mismatches is dropped, never patched.
Re-cut of Q3 by holder: the bank filter missed "J.P. Morgan Chase & Co." (dots), and investment banks were 52 of 81 threshold crossings. Bank crossings drift up whether the bank goes up (+1.7%, days 2–5) or down (+3.2%), so the Q3 "+3.3% after upward crossings" was mostly hedging/stock-lending noise, not stake-building. Strategic holders (not bank, not asset manager): 7 up, 7 down, no evidence either way. Filter fixed (dots ignored, word boundaries so "ubs" no longer matches inside words); the B engine for crossings stays only pending the Q2 result.
Classifier: "document available" notices (codes 002001/002002/002003/002009/008000; 61 of 73 were "other" in Q3, the rest repeated an earlier release) are no longer sent to the LLM, and the English copy of a release already classified in French is no longer re-read.
Temporary: background call cap 800/day for the backfill (as for Q3, D-030), back to 300 afterwards. Checked: directors' dealings (insider buying) are not in the DILA AMF bulk files, so D-022 stays pending.

**Result (same day).** June–August: 504 AMF batches, 1,804 filings, 649 classified (no failures; background cap back to 300). Prices: all 151 histories passed the cross-check (10,546 overlapping closes, none differ by more than 0.2%; one-cent revisions of the close exist, hence the 0.2% tolerance). IBKR history is adjusted for splits and stock dividends (3 splits and 1 stock dividend checked), so D-029's jumps were rights issues or similar; the 30% jump guard stays. The CAC Mid 60 feed was unavailable, so the benchmark is now an equal-weight index of the 151 stocks (`benchmark.csv`); with it the random-day control is ≈ 0 and Q3 was re-run on the same footing (`data/backtest_q3`).
Replicated in both quarters: day 0–1 reactions (guidance raised +4.0%, offers +3.4%, orders +2.9%, capital increases −4.2%); capital increases −4.2% more on days 2–5 (t −3.2); routine "other" news −2.9% over days 2–20 (t −4.4). Not replicated: any positive drift after day 1 (guidance raises, orders, offers, any type of threshold crossing), and the 20–40-day capital-raise slide (Q3 −10.4%, Q2 +1.6%).
Changes: strategy v4 (`docs/STRATEGY.md`); generic upward crossings B → C (monitor); large orders A/B → B/C; capital-raise warnings stay on the board 14 days instead of 40; detector texts cite the two-quarter numbers. Offers/control stay A/B because their payoff is mechanical and judged case by case, which a generic event study can't test. Open: whether buying at the open after an overnight release captures part of the day-0 move needs opening prices (not kept in this fetch).

### D-043 · 2026-11-30 · Speed tested: buying at the open does not pay; duplicates removed
**Feed lag.** DILA batch names are in UTC (they looked like negative delays in Paris time). Delay from publication to batch: median 2.0 h, 90% within 3 h. The 07:42 run therefore sees the previous evening's releases but almost none of those published 07:00–09:00 (97–98% arrive after the open).
**Open-entry test** (`backtest/open_entry.py`): for filings published before the open, the return of a buyer at day 0's opening price (to the close of day 0, 1 and 5) vs the equal-weight index, minus random days, split by whether the filing's batch was out by 07:40 Paris. Q3 used the opening prices already on file (all 151 stocks); Jun–Aug used opening prices fetched read-only for the 24 stocks with overnight guidance raises, orders or offers (each stock's closes checked against the earlier fetch; the benchmark leg then comes from the 151-stock index, which moved results by ≤ 0.1 point when tested on Q3). Result: buying at the open on what the run can see lost 0.7% by the close in Q3 (t −2.7) and −1.5% by day 5; Jun–Aug +0.6% (t 0.9). The open overshoots and fades, most clearly after orders (Q3: +6.1% gap, −4.1% by day 1). Overnight guidance raises: +1.5% open to close in Jun–Aug (n=14) and +1.4% in Q3 (n=9), median +0.5%, carried by a few winners (GL Events +18%): tracked, not traded. No faster news source will be built for speed.
**Duplicates.** The event study counted French/English copies and release + regulatory twin separately (13–16% of rows), which inflated n and t. Now one observation per issuer, event type, day 0 (and holder class for crossings). Conclusions unchanged; strategy table updated to the deduplicated numbers.

### D-044 · 2026-11-30 · Offer engine checked deal by deal; base rates in every brief
The event study can't judge the offer engine (any offer filing ≈ +3.6% on day 0–1, nothing after), so `backtest/offers.py` builds a deal table from the Jun–Nov filings and IBKR closes (`docs/research/offers.md`, `data/offers.csv`): offer price parsed by Python, premium over the prior close, spread left at the first close a digest reader could buy, bumps, return to the latest close, tender value. Nine cash deals; partial buybacks (Unify, Belgrano), share exchanges (Carmila, Argan) and unreadable prices are listed, not computed.
Result: the spread left at entry is thin (median 1.4%; Voyageurs du Monde +1.4% over 104 sessions), so a plain spread rarely clears ~1% buying cost for months of capital. The money came from bumps: of 5 freshly announced deals, Exail (+4.3%, 10 days after; +12.4% from entry) and Eurobio (+4.9% after the independent expert, buyout by the majority holder; +5.8% in 51 sessions) were raised.
Changes: an offer is A (look now) only if the spread is ≥ 4% (`strategy.offers.look_now_spread_pct`) or the independent expert's range tops the offer; otherwise B with the reason written out ("thin spread", "trades at the offer", "trades above the offer: the market expects a higher price"). Analyst and Red-team inputs now carry a BASE RATES block computed in Python from our own backtests (`situations/base_rates.py`): the deal table for offers, the pooled two-quarter event study for every situation type.

### D-045 · 2026-12-01 · IR map for the 224 French names (Phase 3 start)
Per SPEC §3.1, one reviewable YAML per company in `ir_maps/<ISIN>.yaml` (committed; corrections go under `manual:`, which the mapper never overwrites), summarised in `docs/IR_MAP.md`.
- Website: taken from the company's own AMF filings ("plus d'informations sur www…"): the domain cited most, weighted towards domains containing the company's name; PR agencies, newswires, regulators and webcast hosts ignored (`sources/ir/websites.py`). Companies with no convincing domain get a name-based guess, kept only if the page title carries the name AND the site has an investor-relations page; a filings domain without the name in it must also show an IR page (this rejected TF1's news site and connect.com for We Connect).
- Crawl (`sources/ir/mapper.py`): robots.txt honoured, ≥ 3 s between requests to a domain, ≤ 10 pages per site, no forms or logins. IR page = finance/bourse host or IR subdomain cited in filings, else the best IR link on the home page (whole-word keywords, so "financement" ≠ "finance"), else the usual paths (/investisseurs/, /investors/, /finance/). Then rules classify links into releases, reports, presentations, calendar, webcasts, analyst coverage, shareholding, governance, email alerts; RSS feeds, webcast hosts and IR platforms are recorded. LLM page classification for the gaps is the next step.
- HTTP: the crawler now uses the macOS trust store (`truststore` dependency) because the bundled certificate list lacked intermediates for some sites (vivendi.com); verification stays on. Unknown hosts and certificate errors are no longer retried.
- User agent: SPEC asks for the user's contact email in it; `CONTACT_EMAIL` is not set in `.env`, so a generic agent is used until the user adds it.
- The project folder moved to `~/Documents/Claude/blind stocks` (user, 1 Dec); the morning scheduled task's prompt was updated to the new path, the venv re-synced (it lives outside the folder), Claude memory notes copied to the new project key.

### D-046 · 2026-12-01 · LLM-assisted pass on IR-map gaps; usage rule; iCloud eviction
Per SPEC §3.1 ("LLM-assisted IR map"), `sources/ir/llm_fill.py` runs Haiku on the maps with gaps (prompts `ir_website.v1`, `ir_pages.v1`): it proposes up to three domains for companies without a verified website (each is crawled and kept only if the page title carries the name and the site has an IR page; rejected proposals are noted, never used), and for known sites it picks IR/releases/reports/... among the NUMBERED links actually found on the home and IR pages, so no URL can be invented; it only fills categories the rules left empty and records them under `llm_filled`. Run: 80 calls, no failures. Coverage 148 → 170 companies with releases and reports (76%); websites 186 → 191; IR pages 169 → 177; 33 still need a manual look (`docs/IR_MAP.md`).
User rule (1 Dec): stop at 70% of the plan's weekly usage. I check `get_usage` between steps; the morning task now starts with the same guard and skips the day at ≥ 70%.
The project folder now sits in iCloud-synced Documents and the disk is down to ~4 GB free, so macOS keeps evicting project files (705, then 673 files "dataless"), and reads time out (the gap-fill's first run crashed on one). Files were re-downloaded; the fix is the user's: Finder "Keep Downloaded" on the folder, free disk space, or move the project out of iCloud (data and venv already live outside it, D-020).
