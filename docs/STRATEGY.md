# Blindspot France: strategy v4 (2026-11-30, D-042; supersedes v3)

**One line:** read every French regulated filing the morning it lands, and act only where structure drives the price: offers, control and forced flows, each judged on its own mechanics. Do not trade generic news drift; two quarters of data say there is none on the long side. An Analyst/Red-team pair plus Python expected value kill most ideas before they reach you.

## What two quarters say (Jun–Aug and Sep–Nov 2026, 151 liquid French names)
Return vs an equal-weight index of the same 151 stocks, minus the same window on random days (the control is ≈ 0). Day 0 = first session the filing could trade. One observation per issuer, event type and day (French/English copies counted once, D-043). Full tables: `docs/research/out_of_sample.md`.

| Event | Day 0–1 (both quarters) | After day 1 | Verdict |
|---|---|---|---|
| Guidance raised (n=38) | **+3.3%** (t 2.4) | days 2–5: +0.3%; days 2–20: −0.5% | Priced at once. Never chase. |
| Takeover offer, any filing (n=39) | **+3.6%** (t 3.0) | days 2–5: +0.5% (Q3 +1.3%, Q2 −0.6%) | No generic drift; edge only in deal mechanics, case by case. |
| Large order / contract (n=46) | **+2.5%** (t 2.4) | days 2–20: Q3 +3.8%, Q2 −4.1% | Priced at once; v3's "+3–4%" did not replicate. |
| Capital increase (n=52) | **−4.2%** (t −4.1) | **days 2–5: −4.4% (t −3.2), both quarters**; days 2–20: Q3 −8.3%, Q2 +2.0% | Replicated short-term slide. Don't buy in the first week. v3's "−16% over 40 days" did not replicate. |
| Guidance lowered (n=7–9) | −14% | days 2–20: −4.0% | Few cases; avoid. |
| Routine "other" news (n=313–364) | 0.0% | **days 2–20: −2.8% (t −4.0), both quarters** | Soft newsflow fades. Never buy on it. |
| Results, no guidance change (n=263) | 0.0% | 0.0% | Priced. |
| Threshold crossing, any holder (n=13–45 per type) | ≈ 0 | nothing consistent for banks, asset managers or strategic holders | v3's "+3.3% after upward crossings" was bank hedging flow plus duplicates in one quarter. Monitor only. |

**Speed does not help (D-043).** The AMF bulk feed arrives about 2 hours after publication, so the 07:42 run sees the previous evening's releases but almost none of the 07:00–09:00 ones (97–98% arrive after the open). On the releases it does see, buying at the open lost money on average in Q3 (−0.7% by that day's close, −1.5% by day 5, t −3) and made nothing significant in Jun–Aug: the open overshoots and fades, most clearly after orders (+6.1% gap, then −4.1% by day 1 in Q3). Overnight guidance raises are the one consistent sign (+1.5% open to close in both quarters, 23 cases, t ≈ 1.5, median +0.5%): tracked, not traded.

**What this means for you.** In these liquid French names, public filings are priced within a day, and the only drifts that repeat are negative. A long-only book can't harvest them, but it can use them to **avoid** buying, or to exit. So the system's edge is not "read the news faster". It is: (1) special situations whose payoff comes from mechanics (offer spread, squeeze-out arithmetic, who needs 90%, who blocks, partial-offer fill), which a generic event study can't test and each brief must justify with Python EV; (2) not losing money on raises and soft news; (3) speed was tested and does not pay (above), so no faster news feed is worth building.

## Engines (priority order)
1. **Offers and control** (A/B). Deal table Jun–Nov 2026 (`docs/research/offers.md`): the spread left for a digest reader is thin (median 1.4%); the payoff came from bumps (2 of 5 fresh deals, +4–5%). So an offer is A only with a ≥ 4% spread or an expert range above the offer; otherwise B, and a brief must show bump grounds: open offers (spread vs offer price, squeeze-out intent, independent expert range), controlling holders creeping toward 90% (A at 80–90%), declared intent to take control (A), holders near 30%, activists, industrial/strategic buyers (B). Judged case by case: brief + red team + Python EV.
2. **Forced flows** (B): accelerated placements at a discount, listing/index changes. Possible reversal after the forced selling.
3. **Large orders** (B if ≥ 10% of market cap and firm, else C): priced on day 0–1 in both quarters, so a brief only checks for under-reaction.
4. **Warnings** (W): capital raises (14 days on the board), serial promotional issuers. Never a new long; exit trigger for holdings.
5. **Monitor** (C): generic threshold crossings, quiet guidance upgrades.

Dropped as entry rules: post-event drift after guidance raises, orders or crossings (no replicated evidence), coverage ≤ 3 as a hard filter (a scoring hint now), Quality-Value as a gate (a lens for the patient book only).

## Costs decide what is tradable (research memo, IBKR Fixed, CHF account)
Round trip ≈ **1.6%** in a €150m Euronext Growth stock (spread is ~90% of it; no FTT on Growth) and ≈ **0.8%** in a €1.2bn Euronext Paris stock (0.4% FTT on buys is half of it). With the 3× rule, a small-cap idea needs **≥ ~5% expected return**. No generic post-event drift in the two-quarter data clears that; only situation-specific payoffs can.

## Sizing and risk (D-026)
Starter 50% of €25k, full ticket when downside is protected (offer floor), position ≤ 1 day of traded value, 5–8 positions, max 2 per engine. Exits: PROCESS.md.

## What you do
Read the briefs the red team passes (0–3 a day, often none: that is the point), check the "verify before acting" list, decide.
