# Blindspot France: strategy v3 (2026-11-29, D-033; supersedes v2)

**One line:** read every French regulated filing the morning it lands, act only on situations where structure (control, offers, forced or non-economic flows) rather than plain news drives the price, and let an Analyst/Red-team pair plus Python expected value kill most ideas before they reach you.

## What the Q3 2026 backtest says (607 events, 145 liquid French names, vs random days in the same stocks)
| Event | After day 1, vs random days | Use |
|---|---|---|
| Guidance raised | +4.2% on day 0–1, then **nothing** | Priced at once. Don't chase. ("Raised + flat" did worse: −2%.) |
| Capital increase | −4.3% on day 0–1, **then −10.6% over 20 days, −16% over 40** (hit rate 17–28%) | Strongest signal, negative. Avoid/exit; revisit sponsor-backed recaps after ~40 days. |
| Promotional releases (serial "news") | −3.0% over 20 days (n=166) | Warning flag on the issuer. |
| Threshold crossing (up) | **+3.3% on days 2–5** (n=60), fades after | Short-horizon entry; speed matters. |
| Takeover offer | **+8.5% over days 2–40** (n=6) | Core engine: offer spread + bump optionality. |
| Large order vs market cap | +3–4% over days 2–20 (n=15–19) | Promising, unproven; keep scoring. |
| Results, no guidance change | ≈ random days | Priced. |

One quarter, small samples, overlapping windows, benchmark is the CAC Mid 60 (small caps approximated). Read as evidence, not proof. Rerun monthly (PROCESS.md).

## Engines (priority order)
1. **Offers and control** (A): open offers (spread vs offer price, squeeze-out intent, independent expert range), controlling holders creeping toward 90%, holders near 30%, declared intent to take control, blocking stakes. French median premia have fallen to ~26% over the last price and only ~10% over the independent expert's value (research memo), so the edge is in the *mechanics*: who needs 90%, who blocks, partial offers and their fill arithmetic (see the Belgrano red-team brief).
2. **Threshold-crossing drift** (B): non-asset-manager crossings upward; entry the next session, horizon about a week; must clear ~3× round-trip cost.
3. **Large orders / disposals** (B): order ≥ 10% of market cap and firm → brief; otherwise monitor.
4. **Warnings** (W): capital raises and serial promotional issuers → never a new long; exit trigger for holdings.

Dropped as entry rules: quiet guidance upgrades (monitor only), coverage ≤ 3 as a hard filter (a scoring hint now), Quality-Value as a gate (a lens for the patient book only).

## Costs decide what is tradable (research memo, IBKR Fixed, CHF account)
Round trip ≈ **1.6%** in a €150m Euronext Growth stock (spread is ~90% of it; no FTT on Growth) and ≈ **0.8%** in a €1.2bn Euronext Paris stock (0.4% FTT on buys is half of it). With the 3× rule, a small-cap idea needs **≥ ~5% expected return**; the 2–5-day threshold-crossing drift (+3.3%) only clears it in tight-spread names.

## Sizing and risk (D-026)
Starter 50% of €25k, full ticket when downside is protected (offer floor), position ≤ 1 day of traded value, 5–8 positions, max 2 per engine. Exits: PROCESS.md.

## What you do
Read the briefs the red team passes (0–3 a day, often none: that is the point), check the "verify before acting" list, decide.
