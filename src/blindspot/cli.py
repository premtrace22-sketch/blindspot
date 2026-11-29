"""Command line: `uv run blindspot <command>`."""

from __future__ import annotations

import argparse

from blindspot import db, log
from blindspot.budget import guard
from blindspot.config import settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="blindspot")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init-db", help="create or upgrade the DuckDB schema")
    sub.add_parser("budget", help="show month-to-date spend vs budget and today's call counts")
    args = parser.parse_args(argv)

    cfg = settings()
    log.configure(cfg.path("paths.log_dir"))
    con = db.connect(cfg.db_file)

    if args.cmd == "init-db":
        print(f"schema ready at {cfg.db_file}")
    elif args.cmd == "budget":
        s = guard.state(con, cfg)
        print(
            f"{s.month}: ${s.spent_usd:.2f} of ${s.budget_usd:.0f} ({s.ratio:.0%}), "
            f"backend={cfg.get('llm.backend')}"
        )
        for p in guard.Priority:
            cap = cfg.get(f"llm.claude_cli.max_calls_per_day.{p.value}")
            print(f"  {p.value} calls today: {guard.calls_today(con, cfg, p)}/{cap}")
        notional = con.execute(
            "SELECT coalesce(sum(notional_usd), 0) FROM spend_ledger WHERE kind = 'llm'"
        ).fetchone()[0]
        print(f"  API-equivalent value of subscription calls to date: ${notional:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
