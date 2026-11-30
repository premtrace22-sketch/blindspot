"""Live board of open situations (D-038): memory across runs.

Merges the situations found in every events directory (backtest, seed_new, daily) into a
persistent board keyed by (isin, kind). Keeps first-seen date and price, latest facts and
brief, and closes or expires situations by type. Writes data/board.csv and docs/BOARD.md.

Run:  scripts/run python -m blindspot.situations.board
"""

from __future__ import annotations

import csv
import json
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from blindspot.backtest.event_study import load_prices
from blindspot.config import settings

PARIS = ZoneInfo("Europe/Paris")
DIRS = ("backtest", "seed_new", "daily")
TTL_DAYS = {
    "offer": 90,
    "control_creep": 120,
    "forced_flow": 20,
    "big_order": 40,
    "warning_dilution": 14,  # D-042: the replicated drift is days 2-5
    "warning_promotional": 90,
    "quiet_upgrade": 10,
}
SHORT_CREEP_TTL = 10  # generic upward crossings: the backtest drift is on days 2-5


def price_on(series: dict[str, float], day: str) -> float | None:
    """Close on or before `day`."""
    past = [d for d in series if d <= day]
    return series[max(past)] if past else None


def main() -> int:
    cfg = settings()
    d = cfg.path("paths.data_dir")
    prices = load_prices(d / "backtest")
    latest = d / "daily" / "prices_latest.csv"
    if latest.exists():
        with open(latest) as fh:
            for r in csv.DictReader(fh):
                if r.get("isin") and r.get("close"):
                    prices.setdefault(r["isin"], {})[r["date"]] = float(r["close"])
    board: dict[tuple[str, str], dict] = {}
    for sub in DIRS:
        f = d / sub / "situations.csv"
        if not f.exists():
            continue
        with open(f) as fh:
            for s in csv.DictReader(fh):
                key = (s["isin"], s["kind"])
                cur = board.get(key)
                if cur is None:
                    board[key] = {
                        **s,
                        "first_seen": s["date"],
                        "last_event": s["date"],
                        "n_events": 1,
                    }
                else:
                    cur["first_seen"] = min(cur["first_seen"], s["date"])
                    cur["n_events"] += 1
                    if s["date"] >= cur["last_event"]:
                        cur.update(
                            {
                                k: s[k]
                                for k in (
                                    "priority",
                                    "headline",
                                    "why",
                                    "facts",
                                    "check",
                                    "source_uid",
                                    "source_sha256",
                                )
                            }
                        )
                        cur["last_event"] = s["date"]
    today = date.today()
    briefs_dir = cfg.root / "docs" / "briefs"
    rows = []
    for (isin, kind), s in board.items():
        ttl = TTL_DAYS.get(kind, 30)
        if kind == "control_creep" and "upward crossing" in s["why"]:
            ttl = SHORT_CREEP_TTL
        age = (today - date.fromisoformat(s["last_event"])).days
        status = (
            "closed"
            if (kind == "offer" and s["priority"] == "C")
            else ("expired" if age > ttl else "open")
        )
        series = prices.get(isin, {})
        p0 = price_on(series, s["first_seen"])
        p1 = price_on(series, today.isoformat())
        chg = round((p1 / p0 - 1) * 100, 1) if p0 and p1 else None
        brief = next(
            (
                b.name
                for b in sorted(briefs_dir.glob("*.md"), reverse=True)
                if b.name != "INDEX.md" and s["company"].lower().replace(" ", "-")[:12] in b.name
            ),
            "",
        )
        rows.append(
            {
                "status": status,
                "priority": s["priority"],
                "company": s["company"],
                "isin": isin,
                "kind": kind,
                "first_seen": s["first_seen"],
                "last_event": s["last_event"],
                "days_open": (today - date.fromisoformat(s["first_seen"])).days,
                "n_events": s["n_events"],
                "price_first_seen": p0,
                "price_now": p1,
                "change_since_first_pct": chg,
                "headline": s["headline"],
                "why": s["why"],
                "facts": s["facts"],
                "brief": brief,
                "source_uid": s["source_uid"],
            }
        )
    order = {"A": 0, "B": 1, "W": 2, "C": 3}
    rows.sort(
        key=lambda r: (r["status"] != "open", order.get(r["priority"], 9), r["last_event"]),
        reverse=False,
    )
    with open(d / "board.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    def fmt(r):
        facts = json.loads(r["facts"]) if r["facts"] else {}
        keys = {
            k: (round(v, 2) if isinstance(v, float) else v)
            for k, v in facts.items()
            if k in ("spread_pct", "offer_price_eur", "stake_pct", "holder", "order_to_mcap_pct")
            and v not in (None, "")
        }
        chg = r["change_since_first_pct"]
        brief = f" · brief: [{r['brief']}](briefs/{r['brief']})" if r["brief"] else ""
        return (
            f"- **{r['company']}** · {r['kind']} · since {r['first_seen']} "
            f"({r['days_open']}d, {r['n_events']} filings) · price "
            f"{'n/a' if chg is None else f'{chg:+.1f}%'} since first seen{brief}\n"
            f"  {r['why']} {keys or ''}"
        )

    open_rows = [r for r in rows if r["status"] == "open"]
    lines = [
        f"# Live board · {datetime.now(PARIS):%Y-%m-%d %H:%M}",
        "",
        f"_{len(open_rows)} open situations across {len({r['isin'] for r in open_rows})} "
        "companies. A = look now, B = worth a look, W = warning (avoid/exit). Closed and "
        "expired ones stay in data/board.csv._",
        "",
    ]
    for prio, title in (("A", "A · look now"), ("B", "B · worth a look"), ("W", "W · warnings")):
        sel = [r for r in open_rows if r["priority"] == prio]
        lines += [f"## {title} ({len(sel)})"] + ([fmt(r) for r in sel] or ["- None."]) + [""]
    recently_closed = [
        r
        for r in rows
        if r["status"] == "closed" and r["last_event"] >= (today - timedelta(days=14)).isoformat()
    ]
    if recently_closed:
        lines += ["## Closed in the last 14 days"] + [
            f"- {r['company']} · {r['kind']} · {r['last_event']}" for r in recently_closed
        ]
    (cfg.root / "docs" / "BOARD.md").write_text("\n".join(lines) + "\n")
    print(
        f"board: {len(open_rows)} open "
        f"(A {sum(r['priority'] == 'A' for r in open_rows)}, "
        f"B {sum(r['priority'] == 'B' for r in open_rows)}, "
        f"W {sum(r['priority'] == 'W' for r in open_rows)}); {len(rows)} total"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
