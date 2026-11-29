"""Second pass for Euronext Paris names still missing a share count (no AMF filing in the
window). Reads shares.csv, tries more XBRL concepts, rewrites shares.csv in place.

Order of preference (all from the latest ESEF report, flagged by method):
  1. ifrs-full:NumberOfSharesIssued / NumberOfSharesOutstanding at period end (exact count)
  2. ifrs-full:WeightedAverageShares (weighted average, approx)
  3. profit attributable to owners / basic EPS (weighted average, approx)
Run:  scripts/run python -m blindspot.phase2.shares_esef
"""

from __future__ import annotations

import csv

from blindspot import log
from blindspot.config import settings
from blindspot.sources import esef
from blindspot.sources.http import PoliteClient

logger = log.get("phase2.shares_esef")
DIRECT = ["ifrs-full:NumberOfSharesIssued", "ifrs-full:NumberOfSharesOutstanding"]
WAVG = ["ifrs-full:WeightedAverageShares"]
NI = ["ifrs-full:ProfitLossAttributableToOwnersOfParent", "ifrs-full:ProfitLoss"]
EPS = [
    "ifrs-full:BasicEarningsLossPerShare",
    "ifrs-full:BasicAndDilutedEarningsLossPerShare",
    "ifrs-full:BasicEarningsLossPerShareFromContinuingOperations",
]


def pick(doc: dict, period_end: str, concepts: list[str], instant_ok: bool = True):
    best = None
    for f in doc.get("facts", {}).values():
        d = f.get("dimensions", {})
        c = d.get("concept")
        if c not in concepts or not esef._undimensioned(f):
            continue
        if not esef._ends_on(d.get("period", ""), period_end):
            continue
        try:
            v = float(f["value"])
        except (TypeError, ValueError):
            continue
        rank = concepts.index(c)
        if best is None or rank < best[0]:
            best = (rank, v)
    return best[1] if best else None


def main() -> int:
    cfg = settings()
    d = cfg.path("paths.data_dir") / "phase2"
    with open(d / "shares.csv") as fh:
        rows = list(csv.DictReader(fh))
    http = PoliteClient(cfg.user_agent)
    fixed = 0
    for r in rows:
        if r["shares"] or r["mic"] != "XPAR" or not r["lei"]:
            continue
        try:
            fl = esef.filings_for(http, r["lei"])
            if not fl:
                r["shares_source"] = "none: no ESEF filing"
                continue
            latest = max(fl, key=lambda a: a.get("period_end") or "")
            doc = http.get_json(esef.BASE + latest["json_url"])
            pe = latest["period_end"]
            v, how = pick(doc, pe, DIRECT), "ESEF NumberOfSharesIssued (period end)"
            if not v:
                v, how = pick(doc, pe, WAVG), "ESEF WeightedAverageShares (approx)"
            if not v:
                ni, eps = pick(doc, pe, NI), pick(doc, pe, EPS)
                v = ni / eps if ni and eps and abs(eps) > 1e-9 else None
                how = "ESEF NI/EPS (weighted avg, approx)"
            if v and v > 10_000:
                r.update(
                    shares=str(round(v)),
                    shares_date=pe,
                    shares_source=how,
                    doc_sha256=latest.get("sha256", ""),
                )
                fixed += 1
            else:
                r["shares_source"] = f"none: ESEF {pe} has no usable share data"
        except Exception as exc:  # noqa: BLE001
            r["shares_source"] = f"none: {type(exc).__name__}"
            logger.warning("esef_shares_failed", isin=r["isin"], error=str(exc))
    with open(d / "shares.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"filled {fixed} more share counts; {http.requests_made} requests")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
