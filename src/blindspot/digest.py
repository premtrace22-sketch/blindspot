"""Morning digest (France): what is new on the situations board, briefs that passed the red
team, warnings, health line. Written to docs/digest/<date>.md (email delivery needs the
user's OK; Phase 8).

Run:  scripts/run python -m blindspot.digest [--events daily] [--days 3]
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from blindspot.config import settings

PARIS = ZoneInfo("Europe/Paris")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", default="daily")
    ap.add_argument("--days", type=int, default=3)
    args = ap.parse_args(argv)
    cfg = settings()
    d = cfg.path("paths.data_dir") / args.events
    since = (date.today() - timedelta(days=args.days)).isoformat()
    sits = []
    if (d / "situations.csv").exists():
        with open(d / "situations.csv") as fh:
            sits = [s for s in csv.DictReader(fh) if s["date"] >= since]
    new_a = [s for s in sits if s["priority"] == "A"]
    new_b = [s for s in sits if s["priority"] == "B"]
    warns = [s for s in sits if s["priority"] == "W"]
    idx = cfg.root / "docs" / "briefs" / "INDEX.md"

    def actionable(ln: str) -> bool:
        """Python gate (D-040): red-team pass AND E[ret] >= 5% AND asymmetry > 1."""
        cells = [c.strip() for c in ln.split("|")]
        if len(cells) < 7 or "pass_to_investor" not in cells[3]:
            return False
        try:
            return float(cells[4]) >= 5.0 and float(cells[5]) > 1.0
        except ValueError:
            return False

    passed = [ln for ln in (idx.read_text().splitlines() if idx.exists() else []) if actionable(ln)]
    n_events = 0
    if (d / "events.csv").exists():
        with open(d / "events.csv") as fh:
            n_events = sum(1 for r in csv.DictReader(fh) if r["published"][:10] >= since)

    def line(s):
        facts = json.loads(s["facts"]) if s.get("facts") else {}
        key = {
            k: (round(facts[k], 2) if isinstance(facts[k], float) else facts[k])
            for k in (
                "spread_pct",
                "stake_pct",
                "order_to_mcap_pct",
                "offer_price_eur",
                "last_close",
            )
            if facts.get(k)
        }
        return f"- **{s['company']}** · {s['kind']} · {s['date']}: {s['why']} {key or ''}"

    today = datetime.now(PARIS)
    out = [f"# Blindspot France · {today:%a %d %b %Y}", ""]
    out += ["## Briefs ready for you (passed the red team)"]
    out += passed or ["- None today. That is normal: most situations do not clear costs."]
    out += ["", "## New priority-A situations"] + ([line(s) for s in new_a] or ["- None."])
    out += ["", "## New priority-B situations"] + ([line(s) for s in new_b[:12]] or ["- None."])
    if len(new_b) > 12:
        out.append(f"- …and {len(new_b) - 12} more in docs/SITUATIONS.md")
    board = cfg.path("paths.data_dir") / "board.csv"
    if board.exists():
        with open(board) as fh:
            live = [
                r
                for r in csv.DictReader(fh)
                if r["status"] == "open" and r["priority"] in ("A", "B")
            ]
        out += ["", f"## Live board: {len(live)} open A/B situations (docs/BOARD.md)"]
        for r in live[:15]:
            chg = r["change_since_first_pct"]
            chg = f"{float(chg):+.1f}%" if chg else "n/a"
            out.append(
                f"- [{r['priority']}] **{r['company']}** · {r['kind']} · open "
                f"{r['days_open']}d · price {chg} since first seen"
                + (f" · brief {r['brief']}" if r["brief"] else "")
            )
    out += ["", "## Warnings (avoid / exit if held)"]
    out += [f"- **{s['company']}** · {s['kind']} · {s['date']}" for s in warns[:10]] or ["- None."]
    free_gb = shutil.disk_usage(str(cfg.path("paths.data_dir"))).free / 1e9
    if free_gb < 5:  # D-041: a nearly full disk stalled the 30 Nov morning run
        out[2:2] = [
            f"> **Disk almost full: {free_gb:.1f} GB free.** macOS slows down and offloads "
            "iCloud files, so runs can stall. Free space on the Mac.",
            "",
        ]
    out += [
        "",
        f"_Health: disk {free_gb:.1f} GB free; {n_events} filings in the last {args.days} days; "
        f"{len(sits)} situations (A {len(new_a)}, B {len(new_b)}, W {len(warns)})._",
    ]
    path = cfg.root / "docs" / "digest" / f"{today:%Y-%m-%d}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out) + "\n")
    print(f"digest written: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
