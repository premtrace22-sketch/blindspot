# Trading costs: French small/mid caps via IBKR Pro (CHF investor)

Checked 2026-11-29 against public pages only (no login). Long only, tickets of €10k–25k, Euronext Paris and Euronext Growth Paris.

## Summary table

| Cost item | Rate | Applies when | Source |
|---|---|---|---|
| IBKR **Fixed** commission (SmartRouting) | 0.05% of value, min €3, no max. Exchange and clearing fees included | Every buy and sell: €10k → €5, €15k → €7.50, €25k → €12.50 | [1] |
| IBKR **Tiered** commission | 0.05% (up to €50m/month), min €1.25, max €29, **plus** Euronext fee of 0.95 bp + €0.13/order, **plus** clearing of €0.10/trade (€0.04 for blue chips) | Per side: €10k → €6.18, €15k → €9.16, €25k → €15.11. **Fixed is cheaper at these ticket sizes** | [1][2] |
| French FTT (TTF) | **0.4%** of purchase price since 1 Apr 2025 (was 0.3%). The 2026 budget (LF 2026) left it unchanged | **Purchases only**, when the company has its registered office in France, its shares are on a *regulated market*, and its market cap was above €1bn on **1 Dec of the prior year**. Intraday round trips are netted. **Euronext Growth is an MTF (not a regulated market), so its shares are out of scope.** The official list is BOFiP **BOI-ANNX-000467**: the 2026 list (caps at 1 Dec 2025) was published 17 Dec 2025; the 2027 list is due around mid-December 2026 | [3][4][5][6] |
| FX, manual CHF↔EUR (IDEALPRO) | 0.20 bp × value, min USD 2 (≈€1.75), plus a small market spread (I assume ≈0.5 bp per side) | Each conversion. Avoid it by keeping a EUR balance | [7] |
| FX, automatic conversion | About 0.03% (3 bp) added to the rate | Buying in EUR with only CHF in the account | [7] |
| Cash interest | EUR above €10k earns BM−0.5% (2.02% now). CHF above CHF 100k is charged −0.477%. Below USD 100k NAV the positive rate is cut pro rata | Holding idle cash. Holding EUR is cheap | [8] |
| Bid-ask spread | **No public source gives spreads by these size bands.** My working estimates: €20–100m: 1.5–4%; €100–300m: 0.8–2%; €300m–1bn: 0.3–1% | Paid in full once per round trip (½ on entry, ½ on exit) | [9][10] |
| Market impact | Square-root rule: impact ≈ Y·σ_daily·√(Q/ADV), with Y ≈ 0.5–1 | Matters once an order is above roughly 5% of average daily value traded | [11] |
| Dividend withholding | French statutory rate: 12.8% for individuals (25% default/corporate). France–Switzerland treaty cap: 15%. **Through IBKR's omnibus account, 25% is withheld in practice.** The DA-1 credits about 12.8%, so about 12.2% of the gross dividend is lost unless reclaimed | Each dividend. A reclaim needs forms 5000/5001 and costs €125 per dividend (Euroclear) plus an IBKR fee. It only pays off when the gross dividend per payment is above about €1,025 | [12][13][14][15] |

## Worked round-trip examples

Assumptions: IBKR Fixed plan; one fill on each side; CHF→EUR before buying and EUR→CHF after selling; the price is unchanged; the €1.2bn stock is on the TTF list.

| € | (a) €150m Growth, 1.5% spread: €15k | (a) €25k | (b) €1.2bn Paris, 0.3% spread: €15k | (b) €25k |
|---|---|---|---|---|
| Commission, buy + sell | 15.00 | 25.00 | 15.00 | 25.00 |
| TTF (buy only) | 0 | 0 | 60.00 | 100.00 |
| Spread (full, once) | 225.00 | 375.00 | 45.00 | 75.00 |
| FX in + out | 5.00 | 6.00 | 5.00 | 6.00 |
| **Round trip** | **245 (1.63%)** | **406 (1.62%)** | **125 (0.83%)** | **206 (0.82%)** |
| Extra if Tiered instead of Fixed | +3.31 | +5.21 | +3.31 | +5.21 |
| Impact stress, *not in the total* (a: ADV €200k, σ 2.5%; b: ADV €3m, σ 1.8%; Y = 0.5) | +103 → 2.32% | +221 → 2.51% | +19 → 0.96% | +41 → 0.99% |

What this shows:
- The spread is most of the cost in (a). In (b) the TTF is the largest single item, about half of the total. A €0.9bn Euronext Paris stock with the same spread would cost about 0.43% round trip, because it pays no TTF.
- Commissions are 0.10% of the position or less in every case. FX costs are negligible unless automatic conversion is used.
- Keeping proceeds in EUR between trades saves about €4–6 per round trip.

## Other frictions

- **Market impact:** a €15–25k order in a €150m Growth name is often 5–15% of ADV. Work it with limit orders over several sessions, and keep each day's fill under about 5–10% of ADV. In (b) the order is under 1% of ADV, so impact is mostly the quoted spread.
- **Fixing (auction) trading:** Euronext moves low-turnover shares to double-auction trading. Keytrade's broker summary [16] gives 11:30 and 16:30 CET; I could not get the auction times from Euronext's own rulebook. In auction mode there is no continuous spread to cross. The cost becomes the auction-price uncertainty, plus partial fills when one side is thin. Use limit orders, never market orders, and expect fills to take several days. A liquidity contract improves how often the shares are quoted and how tight the spread is [9].
- **Price movement while an order is partly filled:** this cost is real but not included in the examples.

## Sources

1. IBKR, European stock commissions (France): https://www.interactivebrokers.com/en/pricing/commissions-stocks-europe.php
2. IBKR, AEB/SBF exchange and clearing fees: https://www.interactivebrokers.com/en/accounts/fees/combinedEurStkFees.php?nhf=T
3. Légifrance, CGI art. 235 ter ZD (current version: "Le taux de la taxe est fixé à 0,4 %"): https://www.legifrance.gouv.fr/codes/id/LEGISCTA000025515885
4. BOFiP BOI-TCA-FIN-10-10 (regulated-market scope): https://bofip.impots.gouv.fr/doctrine/BOI-TCA-FIN-10-10 ; BOI-ANNX-000467 (list as of 1 Dec 2025): https://bofip.impots.gouv.fr/doctrine/BOI-ANNX-000467
5. Legifiscal, rate rise on 1 Apr 2025 under LF 2025 art. 98: https://www.legifiscal.fr/actualites-fiscales/4142-taxe-transactions-financieres-04-1er-avril.html ; Meilleur CTO (updated 8 Oct 2026, LF 2026 unchanged): https://www.meilleur-cto.fr/guides/taxe-transactions-financieres/
6. Euronext, MTFs it operates (Euronext Growth): https://www.euronext.com/fr/reglementation/mtfs-exploites-par-euronext ; IBKR FTT FAQ: https://www.interactivebrokers.com/support/faq/content/charge-french-financial-transactions-tax-118725904
7. IBKR spot currency commissions: https://www.interactivebrokers.com/en/pricing/commissions-spot-currencies.php
8. IBKR interest rates: https://www.interactivebrokers.com/en/accounts/fees/pricing-interest-rates.php
9. AMF (2021), impact of liquidity contracts (Euronext C / Growth): https://www.amf-france.org/sites/institutionnel/files/private/2021-04/202104-amf-impact-of-liquidity-contract_vf.pdf
10. AMF, *Cartographie 2026* (small caps about 30% of trading; no spread breakdown by size): https://www.amf-france.org/sites/institutionnel/files/private/2026-07/Cartographie%202026_01_07_2026.pdf
11. Tóth et al., square-root impact law: https://arxiv.org/abs/1105.1694
12. France–Switzerland tax convention, art. 11 §2a (15%): https://www.impots.gouv.fr/sites/default/files/media/10_conventions/suisse/suisse_convention-avec-la-suisse-impots-sur-le-revenu-et-sur-la-fortune_fd_2125.pdf
13. Clearstream, French relief at source (12.8% for individuals; 25% default): https://clearstream.com/clearstream-en/res-library/market-coverage/relief-at-source-eligibility-documentation-deadlines-french-equities-securities-held-in-ceu--1316690
14. IBKR, French withholding-tax reclaim (street name, €125 Euroclear fee, 2-year deadline): https://www.interactivebrokers.com/support/faq/content/1152810092
15. Mustachian Post forum (2024–25 reports of 25% at IBKR; DA-1 credits 12.8%), anecdotal: https://forum.mustachianpost.com/t/tax-on-french-german-stocks-dividends/11899
16. Keytrade, Paris trading hours: https://keytradebank.be/en/transaction-rules-paris
