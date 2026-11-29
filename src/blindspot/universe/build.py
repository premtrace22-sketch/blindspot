"""France universe for the daily run (D-037).

Liquid listings from the IBKR screener (avg 90-day USD volume >= ~$20k, the D-026 rule:
a position may be up to one day of traded value) matched to ESMA FIRDS for ISIN/LEI.
Banks, insurers and shells are dropped; holding and property companies are KEPT but
tagged (special situations such as partial buyback offers happen there; the investor
decides). Market cap is attached where a share count is known (phase2/caps.csv).

Run:  scripts/run python -m blindspot.universe.build
"""

from __future__ import annotations

import csv

from blindspot.config import settings
from blindspot.phase2.shares import match
from blindspot.sources import firds
from blindspot.sources.http import PoliteClient

DROP = {"bank", "insurer", "shell"}


def main() -> int:
    cfg = settings()
    d = cfg.path("paths.data_dir")
    p2 = d / "phase2"
    listings = []
    for ln in (p2 / "ibkr_liquid_sbf.txt").read_text().splitlines():
        if ln and ln[0].isdigit():
            conid, sym, name, band = ln.split("|")
            listings.append({"conid": conid, "symbol": sym, "name": name, "band": band})
    excl = {}
    for ln in (p2 / "exclusions.txt").read_text().splitlines():
        if ln and ln[0].isdigit():
            c, cat, note = ln.split("|")
            excl[c] = (cat, note)
    http = PoliteClient(cfg.user_agent)
    universe = [i for i in firds.list_shares(http, ["XPAR", "ALXP"]) if i.cfi.startswith("ES")]
    match(listings, universe)
    caps = {}
    if (p2 / "caps.csv").exists():
        with open(p2 / "caps.csv") as fh:
            caps = {r["conid"]: r for r in csv.DictReader(fh)}
    rows, dropped = [], []
    for r in listings:
        cat, note = excl.get(r["conid"], ("", ""))
        if not r["isin"].startswith("FR"):
            dropped.append((r["name"], "no French ISIN in FIRDS"))
            continue
        if cat in DROP:
            dropped.append((r["name"], cat))
            continue
        c = caps.get(r["conid"], {})
        rows.append(
            {
                **r,
                "exclusion_category": cat,
                "exclusion_note": note,
                "mcap_eur_m": c.get("mcap_eur_m", ""),
                "core_eligible": cat == "",
                "special_situations_only": cat != "",
            }
        )
    out = d / "universe"
    out.mkdir(exist_ok=True)
    with open(out / "fr.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(
        f"universe: {len(rows)} French listings ({sum(r['core_eligible'] for r in rows)} core, "
        f"{sum(r['special_situations_only'] for r in rows)} tagged); dropped {len(dropped)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
