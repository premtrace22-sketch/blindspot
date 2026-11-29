# Phase 2 report: France universe (draft, not yet approved)

_2026-11-28. Scope: France, long only, €50m–1bn, ≥ €75k/day, both segments, simple event signals over 1 month (D-019, D-021). Ranked list: [phase2_universe_fr.csv](phase2_universe_fr.csv)._

## Funnel
| Step | Names | Source |
|---|---|---|
| French ordinary shares on Euronext Paris + Growth | 518 | ESMA FIRDS |
| Liquid: 90-day avg $85k–$5m/day (≈ €75k floor, large caps out) | 172 → 158 companies (ETPs removed) | IBKR screener |
| Market cap known (price × shares) | 112 | IBKR price × AMF monthly share filing (75) or ESEF (37) |
| €50m–1bn and not excluded (banks, insurer, REITs, holdcos, shell) | 58 | — |
| Any simple signal in the last month | **9** | AMF filings (DILA) + Haiku extraction + IBKR prices |

## Signals found (1-month window, 156 releases read)
| Company | Signal | Evidence |
|---|---|---|
| **Aubay** | Guidance raised + price flat (−1.4%); buyback | FY26 revenue target raised to €705–710m from €695–705m (28 Oct) |
| Infotel | Sales acceleration; buyback | Q3 sales +11.3% vs +10.4% prior |
| Medincell | Guidance raised (+7.6%); sales acceleration | Raise is by partner Teva (UZEDY outlook), not Medincell's own guidance |
| Lectra | Guidance raised (−9.6%); buyback | EBITDA-margin improvement to beat 120–180bp target; shares fell 19% next day |
| Neurones | Guidance raised (+3.2%) | Operating margin target raised to > 9% |
| Mersen | Guidance raised (−9.7%) | Organic growth 6.5–7.5% from 4–6% |
| Eramet | Guidance raised | Only an operating volume target. The −53% was an unadjusted price series (likely rights-issue detachment on 16 Nov), not a real collapse (D-029) |
| Jacquet Metals | Buyback | Own-share purchases filed |
| Semco Technologies | Buyback | New programme announced |

## Analyst coverage of the 9 signal names (checked 2026-11-28, D-023)
| Company | Independent analysts | Result |
|---|---|---|
| Neurones | 1 | **pass** |
| Infotel | 2 (Portzamparc, Oddo BHF; Euroland likely sponsored) | **pass** |
| Jacquet Metals | 1 live (Oddo BHF) | **pass** |
| Semco Technologies | 2 (Portzamparc, Oddo BHF; Berenberg sponsored) | **pass** |
| Aubay | 3 (Investing.com consensus) to 12 (Simply Wall St) | fail on max-count rule (borderline) |
| Lectra / Mersen / Medincell / Eramet | 6–11 / 7 / 8+ / 5–12 | fail |

Sources: aggregator consensus pages (Investing.com, Easybourse, Idéal Investisseur, StockAnalysis/S&P, Simply Wall St) and company IR pages (Mersen, Medincell); detail in `~/blindspot-local/data/phase2/coverage.txt`. These are secondary sources; IR pages and call participants (SPEC §2) confirm them in Phase 3/5.

**Result: 4 names pass both a signal and the ≤ 3-analyst rule** (Infotel, Neurones, Jacquet Metals, Semco). The other 49 candidates are not yet coverage-checked.

## Strategy v1 applied (D-024, docs/STRATEGY.md)
Quality-Value gate on reported figures (NI > 0, ROE ≥ 10%, P/E ≤ 20): **9 pass** (Infotel, Neurones, Kaufman & Broad, GL Events, Sword, Equasens, Wavestone, Thermador, Aubay*), **13 pending** (no annual figures yet, mostly Euronext Growth). *Aubay passes QV but fails coverage. Jacquet Metals fails QV (ROE 1.6%, P/E 43).
Eligible after coverage + QV: 22 → current watchlist = 2 confirmed (Infotel, Neurones) + 20 needing coverage and/or QV figures.

## Not done / limits (be aware before approving)
1. **Coverage of the 49 other candidates is unchecked**, so watchlist places 5–15 are placeholders.
2. **Only 9 names have a signal in 1 month.** Places 10–25 are filled by the earlier accounting pre-score as tie-breaker, which you deprioritized.
3. **Insider buying is pending** (no documented AMF feed, D-022).
4. **46 liquid names have no market cap** (no share filing in the window; mostly Euronext Growth). They are not in the 58.
5. Exclusion categories are from Claude's knowledge, flagged for verification from annual reports.

## Cost
LLM: 156 Haiku 5.5 calls on the subscription ($0 real cost). Data: ~1 GB of AMF batches downloaded and discarded; ESEF JSON ~100 files; IBKR ~25 connector calls.
