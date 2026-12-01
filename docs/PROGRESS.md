# Progress

Scope since 2026-11-28 (D-009, D-010, D-016, D-027, D-037): **France only, long only, free data, LLM on the Claude subscription.** Universe: 224 French listings for the daily run; 151 liquid names for backtests.

| Phase | Status | Notes |
|---|---|---|
| 0. Scaffold | **Done, awaiting approval** | 24 tests pass. Subscription LLM path verified live (D-017). |
| 1. Source test | **Done, awaiting approval** | See `docs/PHASE1_REPORT.md`. Prices: IBKR connector, 15-min delayed (D-018). |
| 2. Universe | **Done (situation-based, D-026, D-037)** | 224 French listings fed to the daily run; 151 liquid names in backtests. PHASE2_REPORT.md is the earlier screen. |
| 3. Ingestion | **Started (D-045)** | IR map for the 224 names: `ir_maps/*.yaml`, coverage in `docs/IR_MAP.md`. Next: LLM classification for gaps, change detection, document download. |
| 4. Extraction + validation | Not started | |
| 5. Calls | Not started | Koyfin free plan has no transcripts (D-014); IR replays + local Whisper. |
| 6. Signals / scoring / engine | **Partly done (situation-based, D-033, D-042)** | Two-quarter event study (Jun–Nov 2026), detectors, live board, dossiers, Analyst/Red-team briefs with Python EV gate; see STRATEGY v4, PROCESS, research/out_of_sample.md |
| 7. Memos | Not started | Short side off (D-010). |
| 8. Digest + scheduling | **Running (D-035)** | Weekday morning scheduled task → `docs/digest/<date>.md`; no email (needs your OK). |

## Spend to date
| Item | USD |
|---|---|
| LLM API | 0 (Claude subscription; API-equivalent value of all calls to date $5.63, incl. ~1,400 Haiku classifications for two backtest quarters) |
| Market data | 0 |
| Data downloaded | AMF bulk files for Jun–Nov 2026 (batches deleted after filtering); raw filings kept for the universe: 2.1 GB on disk |
| **Total** | **0** |

## Waiting on the user
1. ~~Run `claude auth login`~~ done 2026-11-28.
2. ~~IBKR~~ connected via the Claude connector (D-018).
3. ~~Price source~~ IBKR chosen.
4. Approve Phases 0–1 to start Phase 2 (universe: 518 → 15 + 10 bench).
5. Optional: a contact email for the crawler user agent in `.env` (`CONTACT_EMAIL=`).
