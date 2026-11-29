"""filings.xbrl.org: public index of ESEF annual financial reports (xBRL-JSON)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from blindspot.sources.http import PoliteClient

BASE = "https://filings.xbrl.org"

# Headline concepts we check coverage for (IFRS taxonomy).
HEADLINE = {
    "revenue": ["ifrs-full:Revenue", "ifrs-full:RevenueFromContractsWithCustomers"],
    "operating_profit": ["ifrs-full:ProfitLossFromOperatingActivities"],
    "net_income": ["ifrs-full:ProfitLoss"],
    "equity": ["ifrs-full:Equity"],
    "cash": ["ifrs-full:CashAndCashEquivalents"],
    "op_cash_flow": ["ifrs-full:CashFlowsFromUsedInOperatingActivities"],
    "shares_issued": ["ifrs-full:NumberOfSharesIssued"],
}


@dataclass
class EsefSummary:
    filings: int = 0
    latest_period_end: str | None = None
    latest_published: str | None = None
    latest_json_url: str | None = None
    latest_errors: int | None = None
    headline: dict[str, float | None] = field(default_factory=dict)


def filings_for(http: PoliteClient, lei: str) -> list[dict]:
    import httpx

    try:
        data = http.get_json(f"{BASE}/api/entities/{lei}/filings")
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:  # issuer unknown to the index = no filings
            return []
        raise
    return [d["attributes"] for d in data.get("data", [])]


def _undimensioned(fact: dict) -> bool:
    dims = fact.get("dimensions", {})
    return set(dims) <= {"concept", "entity", "period", "unit", "language"}


def headline_facts(doc: dict, period_end: str) -> dict[str, float | None]:
    """Undimensioned value of each headline concept for the period ending on the report's
    period end (instant at period end, or a duration ending there)."""
    out: dict[str, float | None] = {k: None for k in HEADLINE}
    concept_key = {c: k for k, cs in HEADLINE.items() for c in cs}
    for f in doc.get("facts", {}).values():
        dims = f.get("dimensions", {})
        key = concept_key.get(dims.get("concept"))
        if key is None or out[key] is not None or not _undimensioned(f):
            continue
        if not _ends_on(dims.get("period", ""), period_end):
            continue
        try:
            out[key] = float(f["value"])
        except (TypeError, ValueError):
            continue
    return out


def _ends_on(period: str, period_end: str) -> bool:
    """xBRL-JSON writes period ends as the next midnight (2024-12-31 -> 2025-01-01T00:00:00)."""
    end = period.split("/")[-1].split("T")[0]
    try:
        d, pe = date.fromisoformat(end), date.fromisoformat(period_end)
    except ValueError:
        return False
    return d in (pe, pe + timedelta(days=1))


def summarise(http: PoliteClient, lei: str, fetch_latest: bool = True) -> EsefSummary:
    fl = filings_for(http, lei)
    s = EsefSummary(filings=len(fl))
    if not fl:
        return s
    latest = max(fl, key=lambda a: a.get("period_end") or "")
    s.latest_period_end = latest.get("period_end")
    s.latest_published = latest.get("published") or latest.get("date_added")
    s.latest_json_url = latest.get("json_url")
    s.latest_errors = latest.get("error_count")
    if fetch_latest and s.latest_json_url:
        doc = http.get_json(BASE + s.latest_json_url)
        s.headline = headline_facts(doc, s.latest_period_end)
    return s
