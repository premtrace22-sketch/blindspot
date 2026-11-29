"""Market cap = IBKR last price x latest share count; size range and SPEC exclusions.

Inputs (data/phase2/): ibkr_liquid_sbf.txt, ibkr_prices.txt, shares.csv, exclusions.txt
Output: caps.csv
Run:  scripts/run python -m blindspot.phase2.caps
"""

from __future__ import annotations

import csv

from blindspot.config import settings

HARD_EXCLUDE = {"bank", "insurer", "reit", "nav_holdco", "shell"}


def _pipe(path) -> list[list[str]]:
    return [ln.split("|") for ln in path.read_text().splitlines() if ln and ln[0].isdigit()]


def main() -> int:
    cfg = settings()
    d = cfg.path("paths.data_dir") / "phase2"
    lo = cfg.get("universe.market_cap.FR.min")
    hi = cfg.get("universe.market_cap.FR.max")
    prices = {c: float(p) for c, p in _pipe(d / "ibkr_prices.txt")}
    excl = {c: (cat, note) for c, cat, note in _pipe(d / "exclusions.txt")}
    with open(d / "shares.csv") as fh:
        rows = list(csv.DictReader(fh))
    out = []
    for r in rows:
        price = prices.get(r["conid"])
        shares = int(r["shares"]) if r["shares"] else None
        mcap = price * shares if price and shares else None
        cat, note = excl.get(r["conid"], ("", ""))
        reasons = []
        if not r["isin"].startswith("FR"):
            reasons.append("no French ISIN match in FIRDS")
        if mcap is None:
            reasons.append("market cap unknown (no share count)")
        elif not lo <= mcap <= hi:
            reasons.append(
                f"market cap EUR {mcap / 1e6:,.0f}m outside {lo / 1e6:.0f}-{hi / 1e6:,.0f}m"
            )
        if cat in HARD_EXCLUDE:
            reasons.append(f"excluded: {cat} ({note})")
        out.append(
            {
                **r,
                "price_eur": price,
                "mcap_eur_m": round(mcap / 1e6, 1) if mcap else "",
                "exclusion_category": cat,
                "exclusion_note": note,
                "in_size_range": bool(mcap and lo <= mcap <= hi),
                "passes": not reasons,
                "fail_reasons": "; ".join(reasons),
            }
        )
    fields = list(out[0].keys())
    with open(d / "caps.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(out)
    n = len(out)
    known = sum(1 for o in out if o["mcap_eur_m"] != "")
    in_range = sum(1 for o in out if o["in_size_range"])
    passing = sum(1 for o in out if o["passes"])
    print(
        f"{n} listings | market cap known {known} | in EUR {lo / 1e6:.0f}m-{hi / 1e6:,.0f}m "
        f"{in_range} | pass size + exclusions {passing}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
