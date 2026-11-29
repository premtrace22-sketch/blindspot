"""info-financiere.gouv.fr type-code map. NOTE: its /api/ is robots-disallowed (D-015);
filings are read from the DILA bulk feed (sources/dila.py). Original description:
the official store of regulated information filed
by French issuers. Open licence (Licence Ouverte 2.0), 10k API calls/IP/day."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from blindspot.sources.http import PoliteClient

API = "https://www.info-financiere.gouv.fr/api/explore/v2.1/catalog/datasets/flux-amf-new-prod/records"

# Primary sub-type codes (informationdeposee_inf_stp_pri) grouped by what we use them for.
CATEGORIES = {
    "annual_report": {"002002", "003000"},
    "half_year_report": {"002003", "004000"},
    "quarterly_info": {"005000", "005001", "005002"},
    "voting_rights_capital": {"006000"},  # monthly share count -> shares outstanding
    "own_share_transactions": {
        "013001",
        "013002",
        "013003",
        "013004",
        "013005",
        "013006",
        "013007",
    },
    "liquidity_contract": {"016000"},
    "inside_information": {"001001", "001002", "001006", "001007", "001008", "015000"},
    "news_bank": {"000000", "000010"},
}


@dataclass
class InfoFiSummary:
    total_12m: int = 0
    by_category: dict[str, int] = field(default_factory=dict)
    latest_filing: str | None = None
    latest_voting_rights: str | None = None
    latest_voting_rights_url: str | None = None
    issuer_name: str | None = None
    lei: str | None = None


def filings(http: PoliteClient, isin: str, since: str, limit: int = 100) -> list[dict]:
    out, offset = [], 0
    while True:
        data = http.get_json(
            API,
            params={
                "where": f'identificationsociete_iso_cd_isi="{isin}" AND '
                f'informationdeposee_inf_dat_emt>="{since}"',
                "order_by": "informationdeposee_inf_dat_emt desc",
                "limit": limit,
                "offset": offset,
            },
        )
        rows = data.get("results", [])
        out.extend(rows)
        offset += len(rows)
        if not rows or offset >= data.get("total_count", 0) or offset >= 1000:
            return out


def summarise(http: PoliteClient, isin: str, since: str) -> InfoFiSummary:
    rows = filings(http, isin, since)
    s = InfoFiSummary(total_12m=len(rows))
    counts: Counter[str] = Counter()
    for r in rows:
        code = r.get("informationdeposee_inf_stp_pri")
        for cat, codes in CATEGORIES.items():
            if code in codes:
                counts[cat] += 1
        if code == "006000" and s.latest_voting_rights is None:
            s.latest_voting_rights = r.get("informationdeposee_inf_dat_emt")
            s.latest_voting_rights_url = r.get("url_de_recuperation")
    s.by_category = dict(counts)
    if rows:
        s.latest_filing = rows[0].get("informationdeposee_inf_dat_emt")
        s.issuer_name = rows[0].get("identificationsociete_iso_nom_soc")
        s.lei = rows[0].get("identificationsociete_iso_cd_lei")
    return s
