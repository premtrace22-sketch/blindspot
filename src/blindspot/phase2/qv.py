"""Quality-Value gate + event timing ranking (D-024, docs/STRATEGY.md).

Reported numbers only (latest annual report, no adjustments - user: no accounting fixing):
  P/E = market cap / net income attributable;  ROE = net income / equity;  E/Y = 1 / P/E.
Gate (config strategy.qv_gate): net income > 0, ROE >= min, P/E <= max.
QV score: mean percentile rank of earnings yield and ROE among gate passers
(a 'magic formula'-style rank: good business at a low price).
Final order: coverage-eligible, QV pass, then event points, then QV score.
Euronext Growth names without an annual report extraction stay 'QV pending'.

Run:  scripts/run python -m blindspot.phase2.qv
"""

from __future__ import annotations

import csv

from blindspot.config import settings
from blindspot.phase2.prescore import pct_ranks


def f(x) -> float | None:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def main() -> int:
    cfg = settings()
    d = cfg.path("paths.data_dir") / "phase2"
    roe_min = float(cfg.get("strategy.qv_gate.min_roe"))
    pe_max = float(cfg.get("strategy.qv_gate.max_pe"))
    n_watch = int(cfg.get("universe.watchlist_size"))
    n_bench = int(cfg.get("universe.bench_size"))

    def load(name: str) -> list[dict]:
        with open(d / name) as fh:
            return list(csv.DictReader(fh))

    caps = {r["isin"]: r for r in load("caps.csv") if r["passes"] == "True"}
    fu = {r["isin"]: r for r in load("fundamentals.csv")}
    uni = {r["isin"]: r for r in load("universe_fr.csv")}

    rows = []
    for isin, c in caps.items():
        r, u = fu.get(isin, {}), uni.get(isin, {})
        mcap = f(c["mcap_eur_m"]) * 1e6
        ni, eq = f(r.get("net_income_cur")), f(r.get("equity_cur"))
        pe = mcap / ni if ni and ni > 0 else None
        roe = ni / eq if ni is not None and eq and eq > 0 else None
        if ni is None or eq is None:
            qv = (
                "pending: no annual figures yet (Euronext Growth -> extract in Phase 3)"
                if c["mic"] == "ALXP"
                else "pending: figures missing"
            )
        elif ni <= 0:
            qv = "fail: loss-making"
        elif roe is not None and roe < roe_min:
            qv = f"fail: ROE {roe:.0%} < {roe_min:.0%}"
        elif pe is not None and pe > pe_max:
            qv = f"fail: P/E {pe:.1f} > {pe_max:.0f}"
        else:
            qv = "pass"
        rows.append(
            {
                "isin": isin,
                "name": c["name"],
                "market": c["mic"],
                "mcap_eur_m": c["mcap_eur_m"],
                "liquidity_band_usd": c["band"],
                "pe": round(pe, 1) if pe else "",
                "roe_pct": round(roe * 100, 1) if roe is not None else "",
                "pb": round(mcap / eq, 2) if eq and eq > 0 else "",
                "fy": r.get("period_end", ""),
                "qv": qv,
                "coverage": u.get("coverage", "unchecked"),
                "analysts": u.get("analysts", ""),
                "points": int(u.get("points") or 0),
                "signals": u.get("signals", ""),
                "evidence": u.get("evidence", ""),
                "brokers": u.get("brokers", ""),
                "coverage_sources": u.get("coverage_sources", ""),
                "exclusion_flag": c["exclusion_category"],
            }
        )
    passers = [x for x in rows if x["qv"] == "pass"]
    ey = pct_ranks({x["isin"]: 1 / x["pe"] for x in passers}, +1)
    rr = pct_ranks({x["isin"]: x["roe_pct"] for x in passers}, +1)
    for x in rows:
        x["qv_score"] = round((ey[x["isin"]] + rr[x["isin"]]) / 2, 1) if x["isin"] in ey else ""

    def key(x):
        cov_ok = x["coverage"] in ("pass", "unchecked")
        qv_rank = {"pass": 0}.get(x["qv"], 1 if x["qv"].startswith("pending") else 2)
        return (not cov_ok, qv_rank, -x["points"], -(x["qv_score"] or 0))

    rows.sort(key=key)
    for i, x in enumerate(rows, 1):
        x["rank"] = i
        eligible = x["coverage"] in ("pass", "unchecked") and not x["qv"].startswith("fail")
        x["state"] = ("watch" if x["qv"] == "pass" else "watch (QV pending)") if eligible else "-"
        x["list"] = ""
    eligible = [x for x in rows if x["state"] != "-"]
    for i, x in enumerate(eligible):
        x["list"] = "watchlist" if i < n_watch else "bench" if i < n_watch + n_bench else ""
    fields = [
        "rank",
        "list",
        "state",
        "name",
        "isin",
        "market",
        "mcap_eur_m",
        "pe",
        "roe_pct",
        "pb",
        "fy",
        "qv",
        "qv_score",
        "coverage",
        "analysts",
        "points",
        "signals",
        "evidence",
        "brokers",
        "coverage_sources",
        "liquidity_band_usd",
        "exclusion_flag",
    ]
    for out in (d / "universe_fr.csv", cfg.root / "docs" / "phase2_universe_fr.csv"):
        with open(out, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
    print(
        f"QV pass {len(passers)} | pending {sum(x['qv'].startswith('pending') for x in rows)}"
        f" | eligible (coverage ok, not QV-fail) {len(eligible)}"
    )
    for x in eligible[: n_watch + n_bench]:
        print(
            f"{x['rank']:>2} {x['list']:9s} {x['name'][:24]:24s} {x['market']} "
            f"P/E {x['pe'] or '-':>5} ROE {x['roe_pct'] or '-':>5} cov {x['coverage']:9s} "
            f"pts {x['points']} {x['signals']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
