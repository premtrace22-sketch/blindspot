"""Phase 1 source test, France only (D-010).

Picks a reproducible random sample of active French ordinary shares on Euronext Paris
(XPAR) and Euronext Growth Paris (ALXP) from ESMA FIRDS, then checks each free source:
info-financiere (regulated filings), filings.xbrl.org (ESEF annual reports) and IBKR
contract resolution (only if TWS/Gateway is running). Writes a CSV + JSON summary.

Run:  uv run python -m blindspot.phase1.source_test --n 60
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from dataclasses import asdict
from datetime import UTC, datetime, timedelta

from blindspot import log
from blindspot.config import settings
from blindspot.sources import esef, firds, ibkr, infofi
from blindspot.sources.http import PoliteClient

logger = log.get("phase1")
MICS = {"XPAR": "Euronext Paris", "ALXP": "Euronext Growth Paris"}


def is_ordinary_share(i: firds.Instrument) -> bool:
    # CFI ESVUF* = ordinary shares, voting, unrestricted, fully paid, registered/bearer.
    # Excludes preference shares, rights, warrants (not ES*), and non-French ISINs.
    return i.isin.startswith("FR") and i.cfi.startswith("ESV") and bool(i.lei)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--seed", type=int, default=20261128)
    ap.add_argument("--no-esef-json", action="store_true", help="skip downloading ESEF JSON")
    args = ap.parse_args(argv)

    cfg = settings()
    log.configure(cfg.path("paths.log_dir"))
    out_dir = cfg.path("paths.data_dir") / "phase1"
    out_dir.mkdir(parents=True, exist_ok=True)
    http = PoliteClient(
        cfg.user_agent, min_interval=float(cfg.get("crawl.min_seconds_between_requests_per_domain"))
    )

    universe = [i for i in firds.list_shares(http, list(MICS)) if is_ordinary_share(i)]
    # FIRDS can hold one row per venue; keep one per ISIN, prefer the regulated market.
    by_isin: dict[str, firds.Instrument] = {}
    for i in sorted(universe, key=lambda x: x.mic != "XPAR"):
        by_isin.setdefault(i.isin, i)
    pool = sorted(by_isin.values(), key=lambda x: x.isin)
    counts = {m: sum(1 for i in pool if i.mic == m) for m in MICS}
    logger.info("firds_universe", total=len(pool), **counts)

    rng = random.Random(args.seed)
    sample = rng.sample(pool, min(args.n, len(pool)))

    since = (datetime.now(UTC) - timedelta(days=365)).date().isoformat()
    host, port = cfg.get("ibkr.host"), int(cfg.get("ibkr.port"))
    ib_ports = [port, 7496, 4001, 4002]
    ib_port = next((p for p in ib_ports if ibkr.port_open(host, p)), None)

    ib_results: dict[str, ibkr.IbkrContract] = {}
    if ib_port:
        for r in ibkr.resolve_isins(
            [i.isin for i in sample],
            host,
            ib_port,
            int(cfg.get("ibkr.client_id")),
            expected_primary={"SBF"},
        ):
            ib_results[r.isin] = r

    rows = []
    for n, inst in enumerate(sample, 1):
        row = {
            "isin": inst.isin,
            "lei": inst.lei,
            "name": inst.name,
            "market": MICS[inst.mic],
            "trading_start": (inst.trading_start or "")[:10],
        }
        try:
            fi = infofi.summarise(http, inst.isin, since)
            row.update(
                {
                    "infofi_filings_12m": fi.total_12m,
                    "infofi_latest": (fi.latest_filing or "")[:10],
                    "infofi_voting_rights_latest": (fi.latest_voting_rights or "")[:10],
                    **{f"infofi_{k}": fi.by_category.get(k, 0) for k in infofi.CATEGORIES},
                }
            )
        except Exception as exc:  # noqa: BLE001 - recorded per row
            row["infofi_error"] = f"{type(exc).__name__}: {exc}"[:200]
        try:
            es = esef.summarise(http, inst.lei, fetch_latest=not args.no_esef_json)
            row.update(
                {
                    "esef_filings": es.filings,
                    "esef_latest_period": es.latest_period_end or "",
                    "esef_latest_published": (es.latest_published or "")[:10],
                    **{f"esef_{k}": v for k, v in es.headline.items()},
                }
            )
        except Exception as exc:  # noqa: BLE001
            row["esef_error"] = f"{type(exc).__name__}: {exc}"[:200]
        if ib_port:
            r = ib_results.get(inst.isin)
            row.update(
                {
                    "ibkr_resolved": bool(r and r.resolved),
                    "ibkr_symbol": r.symbol if r else None,
                    "ibkr_primary": r.primary_exchange if r else None,
                    "ibkr_note": r.note if r else "not returned",
                }
            )
        else:
            row["ibkr_resolved"] = None
            row["ibkr_note"] = "TWS/Gateway not running"
        rows.append(row)
        logger.info("sampled", n=n, isin=inst.isin, name=inst.name)

    fields = sorted({k for r in rows for k in r}, key=lambda k: (k not in rows[0], k))
    csv_path = out_dir / "source_test_fr.csv"
    with open(csv_path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    summary = {
        "run_at": datetime.now(UTC).isoformat(),
        "seed": args.seed,
        "firds_universe": {"total": len(pool), **counts},
        "sample": len(rows),
        "requests_made": http.requests_made,
        "ibkr_port": ib_port,
        "sample_instruments": [asdict(i) for i in sample],
    }
    (out_dir / "source_test_fr.json").write_text(json.dumps(summary, indent=2))
    print(f"wrote {csv_path} ({len(rows)} rows, {http.requests_made} requests)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
