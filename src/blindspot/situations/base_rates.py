"""Base rates from our own backtests, handed to the Analyst and Red team as computed facts
(D-044). Python computes every number; the models only read them.

- Offers: the deal table (data/offers.csv from backtest.offers): spreads left at entry,
  how many fresh deals were raised and by how much.
- Every kind: the pooled two-quarter event study for the matching event group (excess vs
  random days, day 0-1 and days 2-5 / 2-20).
"""

from __future__ import annotations

import csv
import statistics as st

from blindspot.backtest.compare import groups, load, vals
from blindspot.backtest.event_study import excess
from blindspot.config import Settings

QUARTERS = ("backtest_q2", "backtest_q3")
KIND_GROUP = {
    "offer": "Takeover offer (any filing)",
    "big_order": "Large order / contract",
    "warning_dilution": "Capital increase",
    "forced_flow": "Capital increase",
    "control_creep": "Crossing up, strategic holder",
    "warning_promotional": "Other news (all)",
    "quiet_upgrade": "Guidance raised",
}
FRESH_PREMIUM_PCT = 15.0  # below this the deal was announced before our data starts


def offer_lines(cfg: Settings) -> list[str]:
    f = cfg.path("paths.data_dir") / "offers.csv"
    if not f.exists():
        return []
    with open(f) as fh:
        rows = [r for r in csv.DictReader(fh) if not r.get("note")]
    fresh = [r for r in rows if float(r["premium_vs_prior_close_pct"]) >= FRESH_PREMIUM_PCT]
    if not fresh:
        return []
    spreads = [float(r["spread_at_entry_pct"]) for r in rows]
    bumped = [r for r in fresh if r["bump"]]
    return [
        f"- French cash offers in Jun-Nov 2026 on our data: {len(rows)} deals; spread left at "
        f"the first close a reader of the morning digest could buy: median "
        f"{st.median(spreads):.1f}% (range {min(spreads):.1f}% to {max(spreads):.1f}%).",
        f"- Of {len(fresh)} freshly announced deals, {len(bumped)} were raised: "
        + (", ".join(f"{r['company']} {r['bump']}" for r in bumped) or "none")
        + ". Without a bump the return was the thin spread, held for months.",
    ]


def event_lines(cfg: Settings, kind: str) -> list[str]:
    label = KIND_GROUP.get(kind)
    data = cfg.path("paths.data_dir")
    if not label or not all((data / q / "event_returns.csv").exists() for q in QUARTERS):
        return []
    loaded = {q: load(data / q) for q in QUARTERS}
    out = []
    for w, desc in (
        ("react_0_1", "day 0-1"),
        ("drift_2_5", "days 2-5"),
        ("drift_2_20", "days 2-20"),
    ):
        v, c = [], []
        for rows, ctrl in loaded.values():
            v += vals(groups(rows)[label], w)
            c += ctrl.get(w, [])
        x = excess(v, c)
        if x.get("excess_pct") is not None:
            out.append(f"{desc} {x['excess_pct']:+.1f}% (t {x['t']:+.1f}, n={x['n']})")
    if not out:
        return []
    return [
        f"- Event study, '{label}', Jun-Nov 2026, vs random days in the same stocks: "
        + "; ".join(out)
        + "."
    ]


def block(cfg: Settings, kind: str) -> str:
    lines = (offer_lines(cfg) if kind == "offer" else []) + event_lines(cfg, kind)
    if not lines:
        return ""
    return "BASE RATES (computed in Python from our own backtests; use as priors):\n" + "\n".join(
        lines
    )
