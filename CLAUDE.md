# Project Blindspot — working notes for Claude

**Read `docs/SPEC.md` at the start of every session.** It is the contract. Then `docs/PROGRESS.md` (where we are) and `docs/DECISIONS.md` (why things are the way they are).

## Who the user is
Finance professional (private credit / special situations), not a software engineer. Claude makes and briefly justifies engineering decisions (log each in `docs/DECISIONS.md`). Ask the user about investment logic, money, anything irreversible.

## Hard rules
- Stop at the end of every phase (SPEC §10): report what works, tests, open issues, spend to date. Wait for approval.
- Ask before: paying for anything, changing any threshold from SPEC, crawling a site whose robots.txt/terms disallow it.
- Never invent data. Missing = `null` + reason. Every stored number carries provenance (source URL, doc SHA-256, page/timestamp, first_seen).
- Point-in-time: anything computed "as of t" may only read rows with `first_seen <= t`.
- LLMs never do arithmetic. Python computes every number; LLMs classify, extract, and write prose from stored facts.
- No order-placement code anywhere. IBKR is read-only.
- All thresholds/weights in `config.yaml`. Secrets in `.env` (never committed).
- Crawling: honour robots.txt, ≤ 1 request / 3 s / domain, UA includes the contact email from `.env`, no logins, no paywalls.

## Stack
Python 3.12 + uv · DuckDB · httpx (+ Playwright only for JS-heavy sites) · pydantic v2 · pytest · ruff · launchd · Docker-ready.

## Current scope (D-009, D-010, D-016)
France only (Euronext Paris + Euronext Growth Paris), long only, 15 names (D-016), free data only, LLM via the
user's Claude subscription (`claude -p`, config `llm.backend: claude_cli`). The SPEC's US,
other-Europe and short-side parts stay in the design but are switched off in config.

## Commands
```
export PATH="$HOME/Library/Python/3.9/bin:$PATH"     # uv lives here (D-008)
uv sync                                             # install deps
scripts/run <cmd>                                    # preferred: syncs + fixes .pth (D-012)
uv run pytest                                       # tests
uv run ruff check src tests && uv run ruff format src tests
uv run blindspot init-db                            # create/upgrade DuckDB schema
uv run blindspot budget                             # spend + subscription call counts
scripts/run python -m blindspot.phase1.source_test --n 60   # Phase 1 France source test
scripts/run python -m blindspot.phase1.dila_test --days 35  # DILA coverage (~1 GB download!)
scripts/run python -m blindspot.phase1.ibkr_test           # needs TWS/Gateway running
scripts/run python -m blindspot.daily                       # collect -> classify -> detect -> briefs
scripts/run python -m blindspot.backtest.event_study        # Q3 event study vs random-day control
scripts/run python -m blindspot.situations.detect --events backtest   # situations board
scripts/run python -m blindspot.situations.brief --manual <csv>       # Analyst + Red-team briefs
scripts/run python -m blindspot.backtest.compare --dirs backtest_q2 backtest_q3   # quarters side by side
scripts/run python -m blindspot.backtest.offers                       # offer deal table + base rates
scripts/run python -m blindspot.sources.ir.mapper [--only-gaps]       # IR map -> ir_maps/*.yaml
scripts/run python -m blindspot.sources.ir.report                     # docs/IR_MAP.md coverage
```

## Architecture map
See `docs/ARCHITECTURE.md`. Package layout (planned):

```
src/blindspot/
  config.py        settings loader (config.yaml + .env)
  db/              DuckDB schema + migrations
  store/           content-addressed raw document store
  jobs/            idempotent job runner, retries, run log
  budget/          LLM cost ledger + guard (80% / 100% rules)
  llm/             Anthropic client wrapper (caching, batch, pydantic outputs)
  sources/         feed adapters, edgar, esef, ibkr, ir/ (platform adapters + generic crawler)
  extract/         classification, schemas, extraction, validation
  normalize/       periods, FX, GAAP/IFRS, adjusted vs reported
  calls/           transcripts, audio, diarization, call deltas
  signals/         lenses, say/do, market confirmation, credit, red flags, costs
  engine/          state machine, gate, hysteresis, call log, pre-event calls
  memo/            decision memos
  digest/          HTML email + Telegram
prompts/           versioned prompt files
data/              raw store + duckdb file (git-ignored)
```
