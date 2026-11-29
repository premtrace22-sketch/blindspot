"""Rough Phase 2 pre-score (SPEC §2: 'rough pre-score from fundamentals, best style lens').

Python computes every number. Inputs: caps.csv (market cap) + fundamentals.csv (ESEF).
Each metric becomes a percentile rank (0-100) within the scored set, so no absolute
thresholds are invented here; each lens = mean of its available metric ranks (min. 2).
Best lens = max of the three. Proper lens scoring with history comes in Phase 6.

Run:  scripts/run python -m blindspot.phase2.prescore
"""

from __future__ import annotations

import csv

from blindspot.config import settings

LENSES = {
    "inflection": [("rev_growth", +1), ("margin_change_pp", +1), ("incremental_margin", +1)],
    "quality": [
        ("roce", +1),
        ("ebit_margin", +1),
        ("fcf_conversion", +1),
        ("net_debt_to_ebit", -1),
    ],
    "cheap": [("ev_ebit", -1), ("fcf_yield", +1), ("ev_sales", -1)],
}


def f(x) -> float | None:
    try:
        return float(x) if x not in ("", None) else None
    except ValueError:
        return None


def metrics(c: dict, fu: dict) -> dict[str, float | None]:
    mcap = f(c["mcap_eur_m"])
    mcap = mcap * 1e6 if mcap else None
    rev, rev0 = f(fu.get("revenue_cur")), f(fu.get("revenue_prev"))
    ebit, ebit0 = f(fu.get("ebit_cur")), f(fu.get("ebit_prev"))
    ni, eq = f(fu.get("net_income_cur")), f(fu.get("equity_cur"))
    cfo = f(fu.get("cfo_cur"))
    capex = (f(fu.get("capex_cur")) or 0) + (f(fu.get("capex_intang_cur")) or 0)
    debt = None
    if f(fu.get("debt_total_cur")) is not None:
        debt = f(fu.get("debt_total_cur"))
    elif f(fu.get("debt_nc_cur")) is not None or f(fu.get("debt_c_cur")) is not None:
        debt = (f(fu.get("debt_nc_cur")) or 0) + (f(fu.get("debt_c_cur")) or 0)
    cash = f(fu.get("cash_cur"))
    net_debt = debt - cash if debt is not None and cash is not None else None
    # IFRS 16: lease principal sits in financing; subtract it so FCF is comparable.
    lease_paid = abs(f(fu.get("lease_paid_cur")) or 0)
    fcf = cfo - abs(capex) - lease_paid if cfo is not None else None
    m: dict[str, float | None] = {k: None for _, ms in LENSES.items() for k, _ in ms}
    m.update(revenue=rev, ebit=ebit, net_debt=net_debt, fcf=fcf)
    if rev and rev0 and rev0 > 0:
        m["rev_growth"] = rev / rev0 - 1
    if rev and ebit is not None:
        m["ebit_margin"] = ebit / rev
        if rev0 and ebit0 is not None:
            m["margin_change_pp"] = (ebit / rev - ebit0 / rev0) * 100
            if rev - rev0 > 0:
                m["incremental_margin"] = (ebit - ebit0) / (rev - rev0)
    if ebit is not None and eq and net_debt is not None and eq + net_debt > 0:
        m["roce"] = ebit / (eq + net_debt)
    if fcf is not None and ni and ni > 0:
        m["fcf_conversion"] = min(fcf / ni, 3.0)
    if net_debt is not None and ebit and ebit > 0:
        m["net_debt_to_ebit"] = net_debt / ebit
    if mcap is not None and net_debt is not None:
        ev = mcap + net_debt
        if ebit and ebit > 0:
            m["ev_ebit"] = ev / ebit
        if rev:
            m["ev_sales"] = ev / rev
    if mcap and fcf is not None:
        m["fcf_yield"] = fcf / mcap
    return m


def pct_ranks(values: dict[str, float], direction: int) -> dict[str, float]:
    items = sorted(values.items(), key=lambda kv: kv[1] * direction)
    n = len(items)
    return {k: (i / (n - 1) * 100 if n > 1 else 50.0) for i, (k, _) in enumerate(items)}


def main() -> int:
    d = settings().path("paths.data_dir") / "phase2"
    with open(d / "caps.csv") as fh:
        caps = {r["isin"]: r for r in csv.DictReader(fh) if r["passes"] == "True"}
    with open(d / "fundamentals.csv") as fh:
        funds = {r["isin"]: r for r in csv.DictReader(fh)}
    scored = {
        i: metrics(caps[i], funds[i]) for i in caps if i in funds and funds[i].get("period_end")
    }
    ranks: dict[str, dict[str, float]] = {i: {} for i in scored}
    for ms in LENSES.values():
        for key, direction in ms:
            vals = {i: m[key] for i, m in scored.items() if m[key] is not None}
            for i, r in pct_ranks(vals, direction).items():
                ranks[i][key] = r
    rows = []
    for isin, c in caps.items():
        row = {
            "isin": isin,
            "name": c["name"],
            "mic": c["mic"],
            "mcap_eur_m": c["mcap_eur_m"],
            "liquidity_band_usd": c["band"],
            "exclusion_flag": c["exclusion_category"],
        }
        if c["exclusion_category"] == "biotech_check" and isin in scored:
            rev = scored[isin].get("revenue")
            if rev is not None and rev < 10_000_000:
                row.update(
                    scored="excluded: pre-revenue biotech (revenue < EUR 10m, ESEF)", revenue=rev
                )
                rows.append(row)
                continue
        if isin in scored:
            m = scored[isin]
            lens_scores = {}
            for lens, ms in LENSES.items():
                rs = [ranks[isin][k] for k, _ in ms if k in ranks[isin]]
                lens_scores[lens] = round(sum(rs) / len(rs), 1) if len(rs) >= 2 else None
            best = (
                max((v, k) for k, v in lens_scores.items() if v is not None)
                if any(v is not None for v in lens_scores.values())
                else (None, "")
            )
            row.update({f"lens_{k}": v for k, v in lens_scores.items()})
            row.update(
                best_lens=best[1],
                best_score=best[0],
                scored="yes",
                period_end=funds[isin]["period_end"],
            )
            row.update({k: (round(v, 4) if isinstance(v, float) else v) for k, v in m.items()})
        else:
            row.update(
                scored="no: no ESEF (Euronext Growth) - extract from reports in Phase 3/4"
                if c["mic"] == "ALXP"
                else "no: ESEF data missing"
            )
        rows.append(row)
    rows.sort(key=lambda r: -(r.get("best_score") or -1))
    fields = sorted(
        {k for r in rows for k in r}, key=lambda k: list(rows[0]).index(k) if k in rows[0] else 999
    )
    with open(d / "prescore.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    s = sum(1 for r in rows if r.get("scored") == "yes")
    print(f"{len(rows)} candidates pass size + exclusions; {s} scored, {len(rows) - s} unscored")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
