"""Headline fundamentals from the latest ESEF annual report (Euronext Paris issuers).

Python only, no LLM. For each LEI: latest filing on filings.xbrl.org, undimensioned facts
for the current and prior period (ESEF reports carry the prior year as comparative).
Missing values stay None with no guessing; a value is only used where the concept is tagged.

Run:  scripts/run python -m blindspot.phase2.fundamentals   (reads data/phase2/caps.csv)
"""

from __future__ import annotations

import csv
from datetime import date, timedelta

from blindspot import log
from blindspot.config import settings
from blindspot.sources import esef
from blindspot.sources.http import PoliteClient

logger = log.get("phase2.fundamentals")

CONCEPTS = {
    "revenue": ["ifrs-full:Revenue", "ifrs-full:RevenueFromContractsWithCustomers"],
    "ebit": ["ifrs-full:ProfitLossFromOperatingActivities"],
    "net_income": ["ifrs-full:ProfitLossAttributableToOwnersOfParent", "ifrs-full:ProfitLoss"],
    "equity": ["ifrs-full:EquityAttributableToOwnersOfParent", "ifrs-full:Equity"],
    "cash": ["ifrs-full:CashAndCashEquivalents"],
    "cfo": ["ifrs-full:CashFlowsFromUsedInOperatingActivities"],
    "capex": [
        "ifrs-full:PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",
        "ifrs-full:PurchaseOfPropertyPlantAndEquipment",
    ],
    "capex_intang": [
        "ifrs-full:PurchaseOfIntangibleAssetsClassifiedAsInvestingActivities",
        "ifrs-full:PurchaseOfIntangibleAssets",
    ],
    "debt_nc": [
        "ifrs-full:NoncurrentBorrowings",
        "ifrs-full:LongtermBorrowings",
        "ifrs-full:NoncurrentPortionOfNoncurrentBorrowings",
        "ifrs-full:NoncurrentFinancialLiabilities",
    ],
    "debt_total": ["ifrs-full:Borrowings"],
    "debt_c": [
        "ifrs-full:CurrentBorrowings",
        "ifrs-full:ShorttermBorrowings",
        "ifrs-full:CurrentPortionOfLongtermBorrowings",
    ],
    "lease_nc": ["ifrs-full:NoncurrentLeaseLiabilities"],
    "lease_c": ["ifrs-full:CurrentLeaseLiabilities"],
}


def _end(period: str) -> date | None:
    try:
        return date.fromisoformat(period.split("/")[-1].split("T")[0])
    except ValueError:
        return None


def extract(doc: dict, period_end: str) -> dict[str, dict[str, float | None]]:
    """{'cur': {...}, 'prev': {...}} for the report period end and one year earlier."""
    pe = date.fromisoformat(period_end)
    ends = {"cur": {pe, pe + timedelta(days=1)}}
    prev = pe.replace(year=pe.year - 1)
    ends["prev"] = {prev, prev + timedelta(days=1)}
    out: dict[str, dict[str, float | None]] = {"cur": {}, "prev": {}}
    rank = {c: i for cs in CONCEPTS.values() for i, c in enumerate(cs)}
    best: dict[tuple[str, str], int] = {}
    for f in doc.get("facts", {}).values():
        d = f.get("dimensions", {})
        concept = d.get("concept")
        key = next((k for k, cs in CONCEPTS.items() if concept in cs), None)
        if key is None or not esef._undimensioned(f):
            continue
        e = _end(d.get("period", ""))
        for which, valid in ends.items():
            if e in valid:
                r = rank[concept]
                if best.get((which, key), 99) > r:  # prefer the first-listed concept
                    try:
                        out[which][key] = float(f["value"])
                        best[(which, key)] = r
                    except (TypeError, ValueError):
                        pass
    return out


def main() -> int:
    cfg = settings()
    log.configure(cfg.path("paths.log_dir"))
    d = cfg.path("paths.data_dir") / "phase2"
    with open(d / "caps.csv") as fh:
        rows = [
            r
            for r in csv.DictReader(fh)
            if r["in_size_range"] == "True" and r["mic"] == "XPAR" and r["lei"]
        ]
    http = PoliteClient(cfg.user_agent)
    out = []
    for r in rows:
        rec = {"isin": r["isin"], "name": r["name"]}
        try:
            fl = esef.filings_for(http, r["lei"])
            if not fl:
                rec["note"] = "no ESEF filing"
                out.append(rec)
                continue
            latest = max(fl, key=lambda a: a.get("period_end") or "")
            doc = http.get_json(esef.BASE + latest["json_url"])
            vals = extract(doc, latest["period_end"])
            rec.update(period_end=latest["period_end"], esef_sha256=latest.get("sha256", ""))
            for which in ("cur", "prev"):
                for k in CONCEPTS:
                    rec[f"{k}_{which}"] = vals[which].get(k)
        except Exception as exc:  # noqa: BLE001 - recorded per row
            rec["note"] = f"{type(exc).__name__}: {exc}"[:150]
        out.append(rec)
        logger.info("fundamentals", isin=r["isin"], name=r["name"])
    fields = ["isin", "name", "period_end", "esef_sha256", "note"] + [
        f"{k}_{w}" for w in ("cur", "prev") for k in CONCEPTS
    ]
    with open(d / "fundamentals.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(out)
    print(f"fundamentals for {len(out)} Euronext Paris names, {http.requests_made} requests")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
