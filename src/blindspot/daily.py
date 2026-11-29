"""Daily run (France): collect last days' AMF filings -> classify -> detect -> brief.

Scheduled for 07:45 Europe/Zurich on weekdays (Phase 8 wires launchd + email). Each step
is resumable; a failed step is logged and the run continues with what succeeded.
Run:  scripts/run python -m blindspot.daily [--days 3] [--no-briefs]
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta

from blindspot import digest, log
from blindspot.backtest import classify, collect
from blindspot.config import settings
from blindspot.situations import board, brief, detect

logger = log.get("daily")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=3, help="lookback window for filings")
    ap.add_argument("--no-briefs", action="store_true")
    args = ap.parse_args(argv)
    cfg = settings()
    log.configure(cfg.path("paths.log_dir"))
    end = date.today()
    start = end - timedelta(days=args.days)
    steps = [
        (
            "collect",
            lambda: collect.main(
                ["--start", start.isoformat(), "--end", end.isoformat(), "--dir", "daily"]
            ),
        ),
        ("classify", lambda: classify.main(["--dir", "daily", "--priority", "daily"])),
        ("detect", lambda: detect.main(["--events", "daily"])),
        ("board", lambda: board.main()),
    ]
    if not args.no_briefs:
        steps.append(("brief", lambda: brief.main(["--events", "daily", "--max", "5"])))
    steps.append(("digest", lambda: digest.main(["--events", "daily"])))
    failures = []
    for name, fn in steps:
        try:
            fn()
        except Exception as exc:  # noqa: BLE001 - keep going, report at the end
            logger.error("daily_step_failed", step=name, error=str(exc))
            failures.append(name)
    print("daily run done" + (f"; failed: {', '.join(failures)}" if failures else ""))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
