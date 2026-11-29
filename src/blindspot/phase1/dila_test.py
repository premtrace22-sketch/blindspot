"""Phase 1: coverage of the DILA/AMF regulated-information feed for French issuers.

Downloads the batches for the last --days days (cached in data/cache/dila, reused later
for the backfill), then measures, for the whole FIRDS universe and for the 60-name sample:
any regulated filing, the monthly share-count filing (code 006000), and filings by type.

Run:  scripts/run python -m blindspot.phase1.dila_test --days 35
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import date, timedelta

from blindspot import log
from blindspot.config import settings
from blindspot.phase1.source_test import MICS, is_ordinary_share
from blindspot.sources import dila, firds, infofi
from blindspot.sources.http import PoliteClient

logger = log.get("phase1.dila")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=35)
    args = ap.parse_args(argv)
    cfg = settings()
    log.configure(cfg.path("paths.log_dir"))
    data_dir = cfg.path("paths.data_dir")
    out_dir = data_dir / "phase1"
    http = PoliteClient(
        cfg.user_agent, min_interval=float(cfg.get("crawl.min_seconds_between_requests_per_domain"))
    )

    end = date.today()
    start = end - timedelta(days=args.days)
    batches = dila.list_batches(http, start, end)
    logger.info("dila_batches", n=len(batches), start=str(start), end=str(end))

    by_isin: dict[str, list[dila.Filing]] = defaultdict(list)
    total, bytes_dl = 0, 0
    for b in batches:
        path = dila.fetch_batch(http, b, data_dir / "cache" / "dila")
        bytes_dl += path.stat().st_size
        for f in dila.iter_filings(path):
            total += 1
            if f.isin:
                by_isin[f.isin].append(f)

    universe = {i.isin: i for i in firds.list_shares(http, list(MICS)) if is_ordinary_share(i)}
    sample = json.loads((out_dir / "source_test_fr.json").read_text())["sample_instruments"]
    code_to_cat = {c: cat for cat, codes in infofi.CATEGORIES.items() for c in codes}

    def stats(isins: list[str]) -> dict:
        n = len(isins)
        any_f = sum(1 for i in isins if by_isin.get(i))
        share_count = sum(
            1 for i in isins if any(f.type_code == "006000" for f in by_isin.get(i, []))
        )
        cats = Counter()
        for i in isins:
            for cat in {code_to_cat.get(f.type_code, "other") for f in by_isin.get(i, [])}:
                cats[cat] += 1
        return {
            "n": n,
            "any_filing": any_f,
            "share_count_filing": share_count,
            "names_with_category": dict(cats.most_common()),
        }

    def by_market(mic: str) -> list[str]:
        return [i for i, inst in universe.items() if inst.mic == mic]

    result = {
        "window": [str(start), str(end)],
        "batches": len(batches),
        "megabytes": round(bytes_dl / 1e6, 1),
        "filings_total": total,
        "filings_with_isin": sum(len(v) for v in by_isin.values()),
        "universe": stats(list(universe)),
        "universe_by_market": {MICS[m]: stats(by_market(m)) for m in MICS},
        "sample": stats([s["isin"] for s in sample]),
        "requests_made": http.requests_made,
    }
    (out_dir / "dila_test_fr.json").write_text(json.dumps(result, indent=2))

    with open(out_dir / "dila_sample_fr.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "isin",
                "name",
                "market",
                "filings",
                "share_count_filings",
                "latest_filing",
                "latest_share_count",
                "types",
            ]
        )
        for s in sample:
            fs = by_isin.get(s["isin"], [])
            sc = [f for f in fs if f.type_code == "006000"]
            w.writerow(
                [
                    s["isin"],
                    s["name"],
                    MICS[s["mic"]],
                    len(fs),
                    len(sc),
                    max((f.published or "" for f in fs), default=""),
                    max((f.published or "" for f in sc), default=""),
                    ";".join(sorted({code_to_cat.get(f.type_code, "other") for f in fs})),
                ]
            )
    print(json.dumps({k: v for k, v in result.items() if k != "universe_by_market"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
