# Morning brief, Sunday 29 Nov 2026

## What changed overnight
- **Strategy v3** (`docs/STRATEGY.md`) and an **operating process** (`docs/PROCESS.md`): Scout → Reader (Haiku) → Detectors (Python) → Analyst (Opus) → Red team (Opus) → expected value (Python) → you.
- **Q3 backtest done** on 607 filings / 145 liquid French names. Plain upgrades are priced on day 1; capital raises keep falling (−10.6% vs control over 20 days); threshold crossings drift +3.3% on days 2–5; offers +8.5% over 40 days (small n).
- **Costs** (`docs/research/costs_france.md`): round trip ≈1.6% in a €150m Growth stock, ≈0.8% in a €1.2bn Paris stock (0.4% FTT). Ideas need ≥ ~5% expected return.
- **French special situations playbook** (`docs/research/france_special_situations.md`) and **live situations** (`docs/research/france_live_situations.md`).

## Today's shortlist: nothing passes yet
Four live situations went through Analyst + Red team (`docs/briefs/INDEX.md`): **Belgrano** (partial buyback at €14 vs €7.44: base case ≈0% once the post-offer drop is counted), **Pierre et Vacances** (E[ret] 2.2%, downside > upside), **Lumibird** (E[ret] 1.4%), **Oeneo** (Tetragon 20% blocking stake: slow option, no anchor). All "needs more work"; none clears the cost hurdle today. Worth your 10 minutes: the Belgrano and Oeneo briefs, for the logic.

## Board
`docs/SITUATIONS.md`: 3 offers (A, two already closed), 22 B-situations (mostly threshold crossings), 78 warnings (53 dilution, 25 promotional issuers).

## Open items
1. 195 late-November filings still to classify (tomorrow's allowance), then rerun detectors.
2. Daily run (`scripts/run python -m blindspot.daily`) works on demand; scheduling (launchd, 07:45) and the email digest are Phase 8.
3. Prices in the unattended run: the IBKR connector works only inside Claude sessions; decide between IB Gateway or the Euronext daily trades file.
4. Your plan: `claude auth status` now shows "pro" (was "max"); tell me if the plan changed so I lower the daily call caps.
5. Nothing is committed to git yet.
