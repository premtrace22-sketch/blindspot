# Blindspot France: operating process (v1, 2026-11-29)

You decide; the tool finds, reads, computes and argues both sides. Everything is France only (D-027), long only, €100–150k across 5–8 positions (D-026).

## The chain (one pass every weekday morning)
| Step | Who | What | Output |
|---|---|---|---|
| 1. Scout | Python | Downloads the night's AMF regulated filings (DILA batches), keeps the ~150–250 eligible French names, deletes the rest | `daily/events.csv` + filing text |
| 2. Reader | Haiku 5.5 | Classifies each filing (offer, threshold crossing, capital raise, order, guidance…) and copies figures *as written* | `daily/events_classified.jsonl` |
| 3. Detectors | Python | Turn facts into situations with computed numbers: offer spread, stake vs 30%/90%, order ÷ market cap, price reaction, discount | `docs/SITUATIONS.md` (priority A/B/C) |
| 4. Analyst | Opus 5.5 | One-page brief per priority-A situation: thesis, why mispriced, bull/base/bear anchored to stated figures | `docs/briefs/*.md` |
| 5. Red team | Opus 5.5 | Argues it is already priced or wrong; verdict pass / needs work / reject | appended to each brief |
| 6. Expected value | Python | Probability-weighted target, bull/bear %, asymmetry; costs (spread, commission, FTT) deducted | in each brief |
| 7. You | — | 15 minutes: read A-briefs that passed the red team; act or pass | your decision |
| 8. Book-keeper | Python | Logs every decision (date, price, size, situation, brief ID) and watches exit triggers | call log (Phase 6) |

## Your time
- **Daily (≈15 min, before the 09:00 open):** read the 0–3 briefs marked *pass_to_investor*. Decide: buy Starter (50% of €25k), full ticket if downside-protected (e.g. offer floor), or pass. Record the decision.
- **Weekly (≈1 h):** review open positions against their thesis-breakers and exit rules; skim B-situations; ask for a deep dive on any (IR deck, latest report, call replay transcript).
- **Monthly:** look at the scorecard: hit rate and payoff per situation type; drop types that lose after costs.

## Entry rules
- Only situations the red team did not reject, and with expected return ≥ 3× round-trip cost (SPEC §5).
- Position ≤ 1 day of median traded value (exit within ~5 days at 20% participation, D-026).
- Max 8 positions; no more than 2 of the same situation type at once (diversify the failure modes).

## Exit rules
- Offer situations: exit at completion, on offer failure (pre-set stop at the undisturbed price), or if the spread closes early.
- Control/creep: exit when the expected offer comes (tender or sell) or if the holder sells down / withdraws intent.
- Capital/forced-flow: exit when the flow is done and the gap closed, or after 40 trading days.
- Quiet upgrades / orders: exit at re-rating target, on a negative release, or after 120 trading days without progress (STRATEGY.md).

## Learning loop (what keeps the edge honest)
Every situation, acted on or not, is scored afterwards (returns at 5/20/40 days vs control). The backtest event study is rerun monthly on the latest quarter (`backtest.event_study`, then `backtest.compare` across quarters), and the offer deal table with it (`backtest.offers`), which also refreshes the base rates the briefs receive. A situation type survives only if it beats the random-day control after costs over at least 20 cases.

## Sources, in order of trust (D-031)
AMF regulated filings → company IR (decks, reports, coverage page, calendar) → call transcripts (public replays transcribed locally) → IBKR prices → everything else (aggregators, social media) as context only.
