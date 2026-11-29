"""Phase 1 IBKR check on the same France sample (read-only).

Needs TWS or IB Gateway running, logged in, with API enabled
(Configure > API > Settings: "Enable ActiveX and Socket Clients", "Read-Only API" ticked).
Run:  scripts/run python -m blindspot.phase1.ibkr_test
"""

from __future__ import annotations

import csv
import json
from dataclasses import asdict

from blindspot.config import settings
from blindspot.sources import ibkr


def main() -> int:
    cfg = settings()
    d = cfg.path("paths.data_dir") / "phase1"
    sample = json.loads((d / "source_test_fr.json").read_text())["sample_instruments"]
    host = cfg.get("ibkr.host")
    port = next(
        (p for p in (int(cfg.get("ibkr.port")), 7496, 4001, 4002) if ibkr.port_open(host, p)), None
    )
    if port is None:
        print("TWS/IB Gateway not reachable on 7497/7496/4001/4002: start it and enable the API.")
        return 1
    cid = int(cfg.get("ibkr.client_id"))
    contracts = ibkr.resolve_isins(
        [s["isin"] for s in sample], host, port, cid, expected_primary={"SBF"}
    )
    resolved = {c.isin: c.con_id for c in contracts if c.resolved and c.con_id}
    bars = {b.isin: b for b in ibkr.daily_bars_check(resolved, host, port, cid)}
    with open(d / "ibkr_test_fr.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "isin",
                "name",
                "resolved",
                "symbol",
                "primary",
                "note",
                "bars_ok",
                "bars",
                "first",
                "last",
                "median_traded_value_eur",
                "bars_error",
            ]
        )
        for s, c in zip(sample, contracts, strict=True):
            b = bars.get(s["isin"])
            w.writerow(
                [
                    s["isin"],
                    s["name"],
                    c.resolved,
                    c.symbol,
                    c.primary_exchange,
                    c.note,
                    b.ok if b else None,
                    b.bars if b else None,
                    b.first if b else None,
                    b.last if b else None,
                    round(b.median_traded_value_eur) if b and b.median_traded_value_eur else None,
                    b.error if b else None,
                ]
            )
    n = len(sample)
    print(
        f"contracts on SBF: {len(resolved)}/{n}; daily bars: "
        f"{sum(1 for b in bars.values() if b.ok)}/{len(resolved)}"
    )
    print(json.dumps([asdict(b) for b in bars.values() if not b.ok][:5], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
