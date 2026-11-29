# Pierre et Vacances · offer · 2026-11-27

_Analyst situation_brief.v1 + Red team situation_redteam.v1 (claude-opus-5-5), 2026-11-29 09:30. Numbers in 'Expected value' are computed in Python from the scenario anchors. Not investment advice: a brief for your own judgment._

**Thesis.** Mubadala Capital has pre-agreed a takeover offer (OPA) for Pierre et Vacances, announced 22 Jun, at €1.90 per share. That €1.90 includes a €0.11 distribution (€1.79 cash ex-distribution), plus €0.10 more if a squeeze-out (RO) happens. Irrevocable commitments cover 80.13% of capital. At €1.87 the stock prices the €1.90 deal almost fully and gives little value to the RO kicker. Crossing the French 90% RO threshold needs only about half of the remaining ~19.9% float, which would lift total value to €2.00 (+6.9%) by H1 2027, against about −25% to the €1.41 undisturbed price if the deal breaks.

**Why mispriced.** This is small-cap merger arbitrage with an unusual payment structure: a distribution embedded in the headline price, an unconfirmed ex-date and a bonus that depends on the squeeze-out. That makes the spread hard to read on screens, so specialist arbitrage desks set the price and generalists stay away. Regulatory approvals are still pending, the filing is not due until Q1 2027 and closing is H1 2027. That 6+ month wait with binary break risk keeps capital-constrained arbitrageurs from closing the RO gap. With 80% locked up, the free float is thin and illiquid, which also caps how much arbitrage capital can come in.

| Scenario | Prob. | Target € | Basis |
|---|---|---|---|
| bull: Approvals obtained and the offer closes in H1 2027. Tenders plus irrevocables pass the 90% RO threshold, so all holders get €1.90 including the €0.11 distribution, plus the €0.10 bonus. | 50% | 2.0 | offer price €1.90 + €0.10 squeeze-out bonus |
| base: The offer closes but tenders fall short of 90%, so there is no RO and no bonus. The investor tenders and collects €1.90 (€1.79 cash + €0.11 distribution). Gain is about 1.6% over ~6–7 months. | 42% | 1.9 | offer price incl. €0.11 distribution |
| bear: Regulatory refusal, a failed condition or the commitments lapse, and the offer is withdrawn. The stock falls back toward the pre-deal level. | 8% | 1.41 | undisturbed pre-announcement price |

**Expected value (Python):** {'expected_price': 1.91, 'expected_return_pct': 2.2, 'bull_pct': 7.0, 'bear_pct': -24.6, 'asymmetry': 0.28}

**Catalysts:** Confirmation of the ex-date and payment date of the €0.11 distribution, and whether it depends on the offer (date unknown); Regulatory approvals obtained; which authorities, including any French foreign-investment screening, is unknown; Offer filed with the AMF (regulator) and the Finexsi independent-expert fairness report published (by Q1 2027); AMF clearance and offer period opens; any price improvement; Offer result published: whether the 90% capital and voting-rights RO threshold is crossed (H1 2027); Squeeze-out carried out and €0.10 bonus paid (H1 2027)

**Thesis breakers:** The share already trades ex-€0.11, or the distribution is not paid to current buyers. Then the comparison is €1.87 against €1.79 cash and the spread is negative unless the RO happens.; The €0.10 bonus is not paid to holders who tender into the offer, only to shares squeezed out, or it carries other conditions; An irrevocable gives a walk-away right (for example, release if a competing offer appears), or less than 80.13% is actually tendered; A regulatory approval is refused, or the timetable slips beyond Q1 2027 filing / H1 2027 closing, which cuts the annualised return below the investor's hurdle; The offer has a high acceptance threshold or other conditions not yet disclosed, or the RO test counts double voting rights in a way that makes 90% harder to reach; The stock rises above €2.00 before the offer, so all upside is already priced in

**Verify before acting:**
- The primary sources, not the secondary memo: the AMF pre-offer announcement (22 Jun) and Pierre et Vacances releases. Check the exact price split (€1.79 cash + €0.11 distribution), the €0.10 RO bonus mechanics and who gets it, and the offer conditions.
- The €0.11 distribution: ex-date, record date, payment date, whether it depends on the offer, and whether today's €1.87 is cum-distribution
- The irrevocables for 80.13%: who signed them, whether the percentage is of capital or voting rights, any release or termination clauses, and whether any of these holders also hold warrants or other dilutive instruments that could change the share count. The ISIN is also unknown.
- The regulatory approvals still pending, and any long-stop or drop-dead date in the agreement with Mubadala
- The non-committed float: who holds it, and whether ~9.87% of capital can realistically be gathered to cross 90%. Also check the Finexsi report when published, and whether minority-holder associations plan to challenge the offer.
- Liquidity: average daily traded value on Euronext Paris (ticker VAC), to check that a €12–25k position can be built at or below €1.87

## Red team: needs_more_work
**Strongest objection.** The €1.90 headline includes a €0.11 distribution whose ex-date nobody has confirmed. If €1.87 is already ex-distribution or the buyer doesn't get the €0.11, the comparison is €1.87 against €1.79 cash (−4.3%), and the trade only works if the 90% squeeze-out happens. Even if the €0.11 is still attached, the no-squeeze-out case pays only +1.6% over 6–7+ months, about 3% a year, which is roughly what cash pays, so nearly all the value sits in the squeeze-out, and the brief gives it 50% with no evidence about who owns the float.

- The market has already priced this. At €1.87, ignoring the squeeze-out, the price implies about a 6% chance the deal breaks (1.90(1−p)+1.41p = 1.87), close to the Analyst's own 8%. So the only disagreement with the market is the squeeze-out odds, and the brief gives no fact to support 50%.
- The brief's expected value (0.5×2.00 + 0.42×1.90 + 0.08×1.41 ≈ €1.91) is only about +2.2% gross over at least 6–7 months. After carry, trading costs and a thin-float bid/ask, that is close to zero.
- Who holds the remaining ~19.9% of capital is unknown. Crossing 90% needs about half of it to tender, and the threshold applies to both capital and voting rights. Holders who don't tender are needed to reach 90% and know the €0.10 depends on them, so holdouts become more likely. Retail or dormant holders often don't tender at all.
- Who receives the €0.10 bonus is not set out. If it goes only to squeezed-out shares, or comes with extra conditions, holders who tender may get nothing from it.
- The timetable is long and open-ended. The pre-offer has run since 22 Jun with no AMF filing after more than 5 months; filing is 'by Q1 2027', closing 'H1 2027', regulatory approvals are pending and unnamed, and no long-stop date is known. Any slip cuts an already marginal annualised return.
- All of this rests on one secondary memo ('verify on the AMF filing before acting'), and the ISIN is unknown. The irrevocables, conditions, any release clauses and the price split are unverified.
- The 80.13% irrevocables may not hold. Release clauses, for example if a competing offer appears, and whether the figure counts capital or voting rights, are not disclosed. A shortfall in actual tenders kills the squeeze-out case.
- The €1.41 bear price is the undisturbed level from June and may not be a floor. After a regulatory or condition-driven break, the stock could trade below its pre-deal price.
- If the €0.11 is paid as a distribution rather than as offer cash, some investors may face dividend withholding or different tax treatment, so its net value may be below €0.11. The brief treats it at face value.
- Liquidity and exit: with 80% locked up, the free float is thin. Exiting before the deal closes after bad news would be at a deep discount; a €12–25k position may be fine to build but hard to sell into a break.
- Nobody is shown with a reason to raise the price. Mubadala already holds commitments for 80%, there is no rival bidder, and Finexsi's fairness report is still to come. A higher offer is unlikely.

**Probability adjustments:** Bull (squeeze-out at €2.00): 0.50 → 0.35. Nothing in the evidence shows half the uncommitted float will tender, the test is on both capital and votes, and holdouts are rational.; Base (closes at €1.90, no squeeze-out): 0.42 → 0.55. The usual result when 80% is committed and the rest is a scattered float is that the offer closes below 90%.; Bear (break to about €1.41): 0.08 → 0.10. Approvals are pending and unnamed, there is no known long-stop date, the timetable is long and nothing has been filed after 5 months. Adjusted expected value ≈ €1.886 (+0.9% gross), below carry.; Override: if the stock is confirmed ex-€0.11, the base case becomes €1.79 (−4.3%) and the trade is negative in expected value unless the squeeze-out happens.

_Verdict reason: Whether the trade has positive expected value depends on two things the brief hasn't checked in the primary filing: the €0.11 ex-date and who receives the €0.10 squeeze-out bonus. Even in the best reading, the upside over cash is small and depends on squeeze-out odds the brief assumed without evidence._

Source: AMF filing research-memo (sha256 n/a…)