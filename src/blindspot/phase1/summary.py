"""Turn data/phase1/source_test_fr.csv into the coverage table used in the Phase 1 report.

Run:  scripts/run python -m blindspot.phase1.summary
"""

from __future__ import annotations

import csv
import json
import statistics as st
from collections import Counter

from blindspot.config import settings
from blindspot.sources import esef, infofi


def _int(x) -> int:
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return 0


def main() -> int:
    d = settings().path("paths.data_dir") / "phase1"
    with open(d / "source_test_fr.csv") as fh:
        rows = list(csv.DictReader(fh))
    meta = json.loads((d / "source_test_fr.json").read_text())
    n = len(rows)
    by_mkt = Counter(r["market"] for r in rows)

    def share(pred) -> str:
        k = sum(1 for r in rows if pred(r))
        return f"{k}/{n} ({k / n:.0%})"

    lines = [
        f"FIRDS universe: {meta['firds_universe']}",
        f"Sample: {n} ({dict(by_mkt)}), seed {meta['seed']}, "
        f"{meta['requests_made']} HTTP requests, IBKR port: {meta['ibkr_port']}",
        "",
        "| Check | Coverage |",
        "|---|---|",
        f"| info-financiere: any regulated filing, last 12m | "
        f"{share(lambda r: _int(r.get('infofi_filings_12m')) > 0)} |",
    ]
    for cat in infofi.CATEGORIES:
        lines.append(
            f"| info-financiere: {cat.replace('_', ' ')} | "
            f"{share(lambda r, c=cat: _int(r.get('infofi_' + c)) > 0)} |"
        )
    lines.append(
        "| info-financiere: share-count filing in last 60 days | "
        f"{share(lambda r: (r.get('infofi_voting_rights_latest') or '') >= '2026-09-29')} |"
    )
    lines.append(
        f"| ESEF: any annual report on filings.xbrl.org | "
        f"{share(lambda r: _int(r.get('esef_filings')) > 0)} |"
    )
    lines.append(
        f"| ESEF: FY2025 report present | "
        f"{share(lambda r: (r.get('esef_latest_period') or '') >= '2025-06-30')} |"
    )
    for k in esef.HEADLINE:
        lines.append(
            f"| ESEF latest report has {k.replace('_', ' ')} | "
            f"{share(lambda r, k=k: bool(r.get('esef_' + k)))} |"
        )
    if meta["ibkr_port"]:
        lines.append(
            f"| IBKR contract on SBF | {share(lambda r: r.get('ibkr_resolved') == 'True')} |"
        )
    else:
        lines.append("| IBKR contract on SBF | not run (TWS/Gateway closed) |")
    counts = [_int(r.get("infofi_filings_12m")) for r in rows]
    lines += [
        "",
        f"Regulated filings per name, last 12m: median {st.median(counts):.0f}, "
        f"min {min(counts)}, max {max(counts)}",
        "Latest ESEF period: "
        + str(dict(Counter((r.get("esef_latest_period") or "none")[:4] for r in rows))),
        "Errors: " + str(sum(1 for r in rows if r.get("infofi_error") or r.get("esef_error"))),
        "Names with neither source: "
        + ", ".join(
            r["name"]
            for r in rows
            if not _int(r.get("infofi_filings_12m")) and not _int(r.get("esef_filings"))
        ),
    ]
    for split in ("Euronext Paris", "Euronext Growth Paris"):
        sub = [r for r in rows if r["market"] == split]
        if sub:
            k = sum(1 for r in sub if _int(r.get("esef_filings")) > 0)
            v = sum(1 for r in sub if _int(r.get("infofi_voting_rights_capital")) > 0)
            lines.append(f"{split}: ESEF {k}/{len(sub)}, share-count filings {v}/{len(sub)}")
    out = "\n".join(lines)
    (d / "summary.md").write_text(out + "\n")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
