# Progress

Scope since 2026-11-28 (D-009, D-010, D-016): **France only, long only, 15 names, free data, LLM on the Claude subscription.**

| Phase | Status | Notes |
|---|---|---|
| 0. Scaffold | **Done, awaiting approval** | 24 tests pass. Subscription LLM path verified live (D-017). |
| 1. Source test | **Done, awaiting approval** | See `docs/PHASE1_REPORT.md`. Prices: IBKR connector, 15-min delayed (D-018). |
| 2. Universe | **Draft; superseded by situation-based process (D-026)** | 518 → 158 liquid → 58 in range → 9 with signals → 4 pass ≤ 3 analysts. 49 candidates' coverage unchecked. See PHASE2_REPORT.md |
| 3. Ingestion | Not started | |
| 4. Extraction + validation | Not started | |
| 5. Calls | Not started | Koyfin free plan has no transcripts (D-014); IR replays + local Whisper. |
| 6. Signals / scoring / engine | **Partly done (situation-based, D-033)** | Q3 event study, detectors, Analyst/Red-team briefs; see STRATEGY v3, PROCESS |
| 7. Memos | Not started | Short side off (D-010). |
| 8. Digest + scheduling | Not started | |

## Spend to date
| Item | USD |
|---|---|
| LLM API | 0 (subscription; 2 test calls, API-equivalent $0.13 before the D-017 fix, $0.0003 after) |
| Market data | 0 |
| Data downloaded | ~1 GB (DILA test, deleted) + < 5 MB other |
| **Total** | **0** |

## Waiting on the user
1. ~~Run `claude auth login`~~ done 2026-11-28.
2. ~~IBKR~~ connected via the Claude connector (D-018).
3. ~~Price source~~ IBKR chosen.
4. Approve Phases 0–1 to start Phase 2 (universe: 518 → 15 + 10 bench).
5. Optional: a contact email for the crawler user agent in `.env` (`CONTACT_EMAIL=`).
