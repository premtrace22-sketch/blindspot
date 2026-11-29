"""ESMA FIRDS: official register of instruments admitted to trading on EU venues.
Used to list every share on a venue, with ISIN, LEI, name and status."""

from __future__ import annotations

from dataclasses import dataclass

from blindspot.sources.http import PoliteClient

SOLR = "https://registers.esma.europa.eu/solr/esma_registers_firds/select"


@dataclass(frozen=True)
class Instrument:
    isin: str
    lei: str | None
    name: str
    short_name: str | None
    mic: str
    cfi: str
    currency: str | None
    trading_start: str | None
    status: str | None


def list_shares(http: PoliteClient, mics: list[str], page: int = 500) -> list[Instrument]:
    """All equity shares (CFI 'ES*') on the given MICs that are not terminated."""
    out: list[Instrument] = []
    start = 0
    mic_q = " OR ".join(mics)
    while True:
        data = http.get_json(
            SOLR,
            params={
                "q": "*:*",
                "fq": [
                    f"mic:({mic_q})",
                    "gnr_cfi_code:ES*",
                    "-status:TERM",
                    "latest_received_flag:1",
                ],
                "fl": "isin,lei,gnr_full_name,gnr_short_name,mic,gnr_cfi_code,"
                "gnr_notional_curr_code,mrkt_trdng_start_date,status",
                "rows": page,
                "start": start,
                "wt": "json",
                "sort": "isin asc",
            },
        )
        docs = data["response"]["docs"]
        for d in docs:
            out.append(
                Instrument(
                    isin=d["isin"],
                    lei=d.get("lei"),
                    name=d.get("gnr_full_name", ""),
                    short_name=d.get("gnr_short_name"),
                    mic=d["mic"],
                    cfi=d["gnr_cfi_code"],
                    currency=d.get("gnr_notional_curr_code"),
                    trading_start=d.get("mrkt_trdng_start_date"),
                    status=d.get("status"),
                )
            )
        start += len(docs)
        if not docs or start >= data["response"]["numFound"]:
            return out
