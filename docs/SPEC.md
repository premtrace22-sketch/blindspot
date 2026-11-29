# Project Blindspot — undercovered small-cap monitor (US + Europe)

Build with me a research system that finds listed small caps the sell side ignores, follows 100 of them through their reporting cycles by reading primary sources (IR websites, filings, earnings calls), and issues long and short recommendations. I'm a finance professional (private credit / special situations), not a software engineer: you make and briefly justify engineering decisions; ask me about investment logic, money, or anything irreversible.

## 0. How we work
- First action: save this prompt verbatim as `docs/SPEC.md`. Create `CLAUDE.md` (conventions, commands, architecture map), `docs/DECISIONS.md` (one entry per design choice), `docs/PROGRESS.md` (phase status). Re-read SPEC.md at the start of every session.
- Build in the phases of §10. At the end of each phase report what works, test results, open issues and spend to date, then stop until I approve.
- Ask before: paying for anything, changing a threshold in this spec, crawling a site whose robots.txt or terms disallow it.
- Default stack (deviate only with a DECISIONS.md entry): Python 3.12 + uv, DuckDB, httpx + Playwright for JS-heavy sites, pydantic, pytest, ruff; launchd scheduling on my Mac; Docker-ready to move to a small VPS later.
- All thresholds and weights in `config.yaml`; secrets in `.env`, never committed.
- Never invent data. Missing = null + reason. Every stored number carries provenance: source URL, document hash, page or timestamp, first-seen time.

## 1. Edge thesis (design everything around it)
Information diffuses slowly in stocks nobody models (Hong, Lim & Stein 2000: momentum is stronger in low-coverage stocks). Results, guidance changes and insider buys get priced over weeks, not minutes. We win by (a) reading every primary document faster and more completely than the market, (b) keeping score on management over time (guidance vs delivery), (c) catching the moment of discovery: coverage initiations, index inclusion, uplistings, buybacks.

## 2. Universe
- Markets: US main boards (NYSE, Nasdaq, NYSE American; no OTC) + Western Europe incl. Nordics and Switzerland, main markets and growth segments (AIM, Euronext Growth, First North, Scale…). Primary listing only, no ADRs. Target 50 US / 50 Europe.
- Size: $100m–3bn (US), €100m–3bn (Europe).
- Undercovered: ≤3 independent sell-side analysts with a live rating or estimates in the last 12 months. Triangulate from (i) the market-data feed, (ii) the company's own IR "analyst coverage" page, (iii) the firms of analysts asking questions on recent calls. Company-sponsored research and UK house-broker/Nomad notes are recorded but don't count. Unknown → flag, never guess.
- Tradable on IBKR: resolve each ISIN to an IBKR contract on its primary exchange via the TWS API; no contract = out.
- Liquidity (my tickets are < €25k): median 60-day traded value ≥ €/$150k, position ≤ 20% of one day's value, median spread ≤ 1.5%, estimated round-trip cost ≤ 2%.
- Excluded in v1: banks/insurers, pre-revenue biotech, exploration miners, REITs and NAV-driven holdcos/funds, SPACs/shells, going-concern warnings, < 2 years of reported history (prospectus/carve-out financials count).
- Selection: rough pre-score from the feed's fundamentals (best style lens, §5) × data richness (reports, decks, webcasts on the IR site); top 100 = watchlist, next 50 = bench (filings + price only). Refine once IR extraction runs. Quarterly review: replace delisted, acquired or filter-breaching names from the bench. A name whose coverage rises above 3 through initiations is "graduating": that's the thesis working, keep it until its recommendation closes.

## 3. Data: the IR website is the source of truth
1. IR website (primary). One-time LLM-assisted IR map per company, saved as reviewable YAML: press releases, reports, presentations, financial calendar, events/webcasts, analyst-coverage page, shareholder structure, governance, RSS, email alerts. Detect common IR platforms and write reusable adapters; generic crawler + LLM page classification as fallback. Daily change detection (sitemap/RSS/hash diff), content-addressed raw store (SHA-256), first-seen timestamps. Respect robots.txt, user agent with my contact email, ≤ 1 request per 3 s per domain, no logins, no paywalls, no scraping of logged-in services (no Koyfin/Godel).
2. Regulators as structured backstop and event triggers: SEC EDGAR (submissions and XBRL company-facts APIs; 10-K/10-Q/8-K, Form 4, 13D/G, DEF 14A); filings.xbrl.org public API for European ESEF annual reports (cross-check extracted numbers); national regulatory news and registers for PDMR transactions (MAR Art. 19), major-holding notifications and public net short positions.
3. One paid market-data feed within budget (candidates: FMP, EODHD, Finnhub; verify current plans, prices and terms): EOD prices/volumes, shares outstanding, market cap, FX, corporate actions, analyst counts and estimates, earnings dates as backup to the IR calendar.
4. IBKR, read-only, via ib_async (maintained successor to ib_insync): contract resolution, shortable shares and borrow fee (TWS API + IBKR's published short-stock availability data). Needs TWS/IB Gateway logged in on my Mac: cache results, refresh weekly, never let an IBKR outage break the daily run.
5. Earnings calls: use a transcript if the IR site or feed has one; otherwise download the webcast audio when publicly accessible, transcribe locally on my Mac (Whisper-family model with speaker diarization), map speakers to CEO / CFO / analysts.
6. Optional: a dedicated mailbox subscribed to each company's IR email alerts as an extra real-time trigger. Give me the sign-up links; don't submit forms yourself.

## 4. Extraction and normalisation
- Classify every new document: results, interim/annual report, trading update, guidance change, deck, transcript, CMD, AGM, insider deal, buyback, M&A, management/auditor change, financing.
- Extract into typed schemas: P&L, balance sheet, cash flow, segments, company-specific KPIs (orders, backlog, ARR, churn, volumes, like-for-like…), every guidance statement (metric, period, range, date given), management's key claims. Documents arrive in FR/DE/IT/ES/NL/Nordic languages: normalise to English, keep the original snippet.
- Validate: accounting identities, segment sums, cash-flow tie-out, XBRL cross-check where available. Mismatch → flag, never silently fix.
- Normalise fiscal → calendar periods, currencies, IFRS vs US GAAP, reported vs adjusted (track the gap), share count and dilution. Half-yearly reporters (H1/FY + Q1/Q3 trading updates) are first-class: a "reporting period" is not always a quarter.
- Point-in-time: a score at date t uses only data first seen ≤ t. The 3-year backfill obeys this.

## 5. Signals (Python computes every number; the LLM never does arithmetic)
Three style lenses, each 0–100 with weights in config. A name qualifies through its best lens; the memo names it.
- Operating inflection: revenue growth acceleration over the last 2–3 periods, gross/EBIT margin expansion, incremental margins, book-to-bill and backlog, KPI momentum, beats and raises vs its own guidance, FCF turning positive.
- Quality compounder: ROIC vs cost of capital and its 5-year trend, gross-margin stability, FCF conversion, reinvestment rate and its returns, organic growth, net cash or low leverage, founder/insider ownership, say/do consistency.
- Cheap with a catalyst: EV/EBIT, EV/sales, FCF yield vs own history and vs covered peers (peer sets from industry classification + LLM check of business similarity, larger covered peers included; the gap to them is the mispricing measure); reverse-DCF implied growth vs demonstrated growth; plus a dated catalyst: coverage initiation, index-inclusion candidacy (Russell reconstitution, STOXX/MSCI small-cap reviews), uplisting, buyback size vs float, insider cluster buying, activist stake, dividend initiation.
Cross-cutting:
- Management credibility (say/do): every guidance statement matched with what was delivered, per metric; raise/cut history. This is the core of "following a stock for several quarters".
- Call deltas vs the previous call with the same speakers: tone, hedging, specificity, topics and KPIs added or dropped (dropping a KPI is a flag), questions dodged, number and firms of analysts on the call (new faces = coverage coming).
- Market confirmation: 3/6/12-month relative strength vs IWM (US) and an MSCI Europe small-cap proxy (Europe), post-results drift, volume accumulation, open-market insider buys (CEO/CFO weighted).
- Balance-sheet filter (credit lens): net debt/EBITDA, interest cover, maturities within 24 months vs cash + undrawn facilities, covenant headroom if disclosed, pro-forma refinancing cost at today's rates.
- Red flags (veto or heavy penalty): auditor resignation/change, late filings, restatements, CFO exit, related-party deals, capitalised costs or receivables/inventory growing far faster than sales, positive adjusted EBITDA with persistently negative FCF, dilution > 5%/year, short-seller report.
- Costs: per-market table (IBKR commission, spread, FX conversion from my CHF base, stamp duty/FTT; verify current rates) → round-trip cost per name. Suppress any idea whose expected return is < 3× its round-trip cost.

## 6. Decision engine
- States. Long: Bench → Watch → Candidate → Starter → Buy → Exit. Short: Watch → Short candidate → Short → Cover.
- Conviction gate: the backfill lets the system flag ideas from day one, capped at Starter. A full-conviction Buy or Short needs ≥ 2 live reporting periods tracked since onboarding, with the thesis KPIs confirming.
- Hysteresis: ratings change only when a score crosses its threshold by a margin or on a discrete event. No flip-flopping on noise.
- Exit/Cover when a thesis-breaker triggers, a red flag fires, or remaining upside net of costs drops below threshold.
- Pre-event calls: 10 trading days before every scheduled print, give probabilities (beat / in line / miss vs the company's own guidance and our tracked trajectory) and what to do now. Never output "wait for the print".
- Shorts: deceleration + margin compression, say/do failures, red flags, valuation rich vs trajectory, insider selling. Check IBKR borrow; drop if not borrowable at my size or fee > 10% annualised; flag squeeze risk.
- Decision memo (stronger Claude model, written only from stored facts, each cited by fact ID): rating and conviction; lens; thesis in 3 sentences; why it's mispriced (too small, new listing/spin-off, small home market, complexity, recent transformation, low free float…); bull/base/bear with probabilities and values; expected return net of costs; dated catalysts; thesis-breakers as measurable KPI thresholds; risks specific to this company only, no generic caveats; suggested size as % of a €25k max ticket, scaled by conviction, capped at 20% of daily traded value.
- Call log: every rating change appended (timestamp, price, rating, conviction, probabilities, memo ID); the gate and hysteresis depend on it. No paper portfolio or P&L tracking in v1.
- No order-placement code anywhere in the repo. IBKR access stays read-only.

## 7. LLM use and cost
- Budget $200/month all-in (target ≤ $150). At 80%: pause non-urgent work (backfill, re-processing). At 100%: only the daily run, on the cheaper model. The backfill is a one-off: estimate its cost and show me before running it.
- Cheaper Claude model for classification/extraction, stronger one for decision memos; model IDs and prices in config (check current Anthropic docs).
- Structured JSON outputs validated by pydantic; prompt caching for static instructions; Batch API for the backfill; send long reports page-targeted (locate sections with text search first).
- Log tokens and cost per call; prompts versioned in `prompts/`.

## 8. Output: daily digest
- Mon–Fri 08:00 Europe/Zurich: after European 07:00 releases, before the open, includes the previous evening's US prints. HTML email; Telegram optional via config.
- English, dense, opinionated. Bold section headers, bold every company name, no generic risk caveats, no sources section; compact inline refs on new claims (e.g. [H1-26 report p.12]). Quiet day = short digest, no padding.
- Sections: Rating changes (new Starter/Buy/Short/Exit/Cover, one paragraph each) → What changed in 24h (only events that moved a score: results, guidance, insider deals, coverage changes, red flags) → Upcoming prints, next 10 days (pre-event call + action now) → Biggest score movers. Monday edition adds the top-10 long / top-5 short ranking, watchlist in/out, and spend vs budget. One-line health footer (docs processed, failures).

## 9. Engineering non-negotiables
Idempotent, resumable jobs; retries with backoff; structured logs; email alert if a daily run fails; pytest with fixtures from real documents (a US 10-Q, a French or German half-year report, a transcript); per-company data-health view (last document seen, extraction coverage, validation failures).

## 10. Phases (stop after each)
0. Scaffold: repo, docs, config, secrets, budget guard.
1. Source test: test 2–3 feeds on 30 US + 30 European small caps (market cap, liquidity, analyst counts, estimates) and IBKR contract resolution + shortability on the same 60. Recommend one feed and list its gaps.
2. Universe: full screen → eligible list → top 100 + bench 50, as a CSV with the reason each name qualifies. I approve the list.
3. Ingestion: IR maps + crawlers for the 100, EDGAR, ESEF, feed, document store, 3-year backfill. Target ≥ 90 of 100 IR sites mapped with reports and releases detected.
4. Extraction + validation. Target ≥ 98% agreement with XBRL on headline items where XBRL exists.
5. Calls: transcripts/audio, transcription, call deltas.
6. Signals, scoring, state machine, gate. Sanity check on the point-in-time backfill (do top-scored names beat bottom-scored ones over the next 6 months?). Report it, don't optimise on it.
7. Decision memos + short-side borrow checks.
8. Daily digest, launchd scheduling, failure alerts.

Start with Phases 0–1. Before writing code, give me a one-page architecture and any question on the investment logic.
