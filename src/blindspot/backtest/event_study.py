"""Event study: is news in French small caps already priced, and where does it drift?

For each classified event (backtest/events_classified.jsonl):
  day0 = first session in which the news could trade (releases after 17:30 Paris or on
         non-trading days -> next session; before 09:00 -> same day; intraday -> same day).
  reference = close of the session before day0.
  Abnormal return (AR) = stock return - benchmark return over the same dates.
  Windows: reaction [0,1], drift [2,5], [2,20], [2,40] trading days after day0.
Grouped by event type, engine sub-type and attention bucket (Friday evening, evening,
busy day, buried key fact). Reports n, mean, median, hit rate, t-stat. Small samples:
read as evidence, not proof.

Inputs: backtest/prices_part_*.csv, backtest/benchmark.csv, phase2/shares.csv (conid->isin).
Run:  scripts/run python -m blindspot.backtest.event_study
"""

from __future__ import annotations

import csv
import json
import math
import statistics as st
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

from blindspot.config import settings

PARIS = ZoneInfo("Europe/Paris")
WINDOWS = {"react_0_1": (0, 1), "drift_2_5": (2, 5), "drift_2_20": (2, 20), "drift_2_40": (2, 40)}


def load_prices(d) -> dict[str, dict[str, float]]:
    """isin -> {date: close}."""
    with open(d.parent / "phase2" / "shares.csv") as fh:
        conid_isin = {r["conid"]: r["isin"] for r in csv.DictReader(fh) if r["isin"]}
    px: dict[str, dict[str, float]] = defaultdict(dict)
    for p in sorted(d.glob("prices_part_*.csv")):
        with open(p) as fh:
            for r in csv.DictReader(fh):
                isin = conid_isin.get(r["conid"])
                if isin and r.get("close"):
                    px[isin][r["date"]] = float(r["close"])
    return px


def load_benchmark(d) -> dict[str, float]:
    with open(d / "benchmark.csv") as fh:
        return {r["date"]: float(r["close"]) for r in csv.DictReader(fh) if r.get("close")}


def day0_index(published: str, dates: list[str]) -> int | None:
    t = datetime.fromisoformat(published).astimezone(PARIS)
    day = t.date().isoformat()
    after_close = (t.hour, t.minute) >= (17, 30)
    for i, d in enumerate(dates):
        if d > day or (d == day and not after_close):
            return i
    return None


JUMP = 0.30  # |close-to-close| move treated as a possible unadjusted corporate action


def has_jump(series: list[float], start: int, end: int) -> bool:
    """IBKR history here is not adjusted for splits/rights issues (D-029): a window that
    contains a >30% one-day move is excluded rather than read as a real return."""
    return any(
        abs(series[i] / series[i - 1] - 1) > JUMP
        for i in range(max(start + 1, 1), min(end, len(series) - 1) + 1)
    )


def window_return(series: list[float], i0: int, a: int, b: int) -> float | None:
    """Return from close(i0+a-1) to close(i0+b); a=0 means from the reference close."""
    start, end = i0 + a - 1, i0 + b
    if start < 0 or end >= len(series):
        return None
    return series[end] / series[start] - 1


def attention(published: str, busy: dict[str, int], buried: bool) -> list[str]:
    t = datetime.fromisoformat(published).astimezone(PARIS)
    tags = []
    if (t.hour, t.minute) >= (17, 30):
        tags.append("evening")
        if t.weekday() == 4:
            tags.append("friday_evening")
    if busy.get(t.date().isoformat(), 0) >= busy.get("_p80", 1e9):
        tags.append("busy_day")
    if buried:
        tags.append("buried_fact")
    return tags or ["normal"]


def summarise(vals: list[float]) -> dict:
    n = len(vals)
    if n == 0:
        return {"n": 0}
    mean = st.fmean(vals)
    sd = st.pstdev(vals) if n > 1 else 0.0
    t = mean / (sd / math.sqrt(n)) if n > 1 and sd > 0 else None
    return {
        "n": n,
        "mean_pct": round(mean * 100, 2),
        "median_pct": round(st.median(vals) * 100, 2),
        "hit_rate": round(sum(v > 0 for v in vals) / n, 2),
        "t": round(t, 2) if t else None,
    }


def excess(vals: list[float], ctrl: list[float]) -> dict:
    """Event mean minus random-day mean, with a two-sample (Welch) t-stat."""
    n, m = len(vals), len(ctrl)
    if n < 2 or m < 2:
        return {"n": n}
    diff = st.fmean(vals) - st.fmean(ctrl)
    se = math.sqrt(st.variance(vals) / n + st.variance(ctrl) / m)
    return {"n": n, "excess_pct": round(diff * 100, 2), "t": round(diff / se, 2) if se else None}


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="backtest", help="data subdir with events and prices")
    args = ap.parse_args(argv)
    cfg = settings()
    d = cfg.path("paths.data_dir") / args.dir
    from blindspot.situations.detect import is_bank_flow

    px = load_prices(d)
    bench = load_benchmark(d)
    from blindspot.situations.parse import load_events

    events = load_events(d / "events_classified.jsonl")
    busy: dict[str, int] = defaultdict(int)
    for e in events:
        busy[e["published"][:10]] += 1
    counts = sorted(busy.values())
    busy["_p80"] = counts[int(0.8 * (len(counts) - 1))] if counts else 0

    rows = []
    for e in events:
        series_map = px.get(e["isin"])
        if not series_map:
            continue
        dates = sorted(d0 for d0 in series_map if d0 in bench)
        i0 = day0_index(e["published"], dates)
        if i0 is None or i0 == 0:
            continue
        s = [series_map[x] for x in dates]
        b = [bench[x] for x in dates]
        rec = {
            "uid": e["uid"],
            "name": e["name"],
            "isin": e["isin"],
            "published": e["published"],
            "event_type": e["event_type"],
            "day0": dates[i0],
            "attention": "+".join(
                attention(e["published"], busy, not e.get("headline_has_key_fact", True))
            ),
            "holder_type": (e.get("threshold") or {}).get("holder_type") or "",
            "holder": (e.get("threshold") or {}).get("holder") or "",
            "direction": (e.get("threshold") or {}).get("direction") or "",
            "bank_flow": is_bank_flow((e.get("threshold") or {}).get("holder")),
            "intends_control": (e.get("threshold") or {}).get("intends_control") or "",
        }
        for k, (a, z) in WINDOWS.items():
            rs, rb = window_return(s, i0, a, z), window_return(b, i0, a, z)
            jump = has_jump(s, i0 + a - 1, i0 + z) if rs is not None else False
            rec[k] = None if rs is None or rb is None or jump else rs - rb
            if jump:
                rec[k + "_excluded"] = "possible corporate action (>30% day move)"
        rows.append(rec)

    # One observation per issuer, event type and day 0 (D-043): FR/EN copies and a release
    # plus its regulatory twin share the same price path, so they are not independent.
    uniq: dict[tuple, dict] = {}
    for r in rows:
        k = (r["isin"], r["event_type"], r["day0"], r["direction"], r["bank_flow"])
        uniq.setdefault(k, r)
    rows = list(uniq.values())

    with open(d / "event_returns.csv", "w", newline="") as fh:
        fields = list(dict.fromkeys(k for r in rows for k in r)) if rows else ["uid"]
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    def table(group_key) -> dict:
        groups = defaultdict(lambda: defaultdict(list))
        for r in rows:
            for g in group_key(r):
                for k in WINDOWS:
                    if r[k] is not None:
                        groups[g][k].append(r[k])
        return {g: {k: summarise(v) for k, v in ks.items()} for g, ks in groups.items()}

    # Control: same windows from every 3rd trading day in every stock (no event selection).
    control = defaultdict(list)
    for series_map in px.values():
        dates = sorted(x for x in series_map if x in bench)
        s_ = [series_map[x] for x in dates]
        b_ = [bench[x] for x in dates]
        for i0 in range(1, len(dates), 3):
            for k, (a, z) in WINDOWS.items():
                rs, rb = window_return(s_, i0, a, z), window_return(b_, i0, a, z)
                if rs is not None and rb is not None and not has_jump(s_, i0 + a - 1, i0 + z):
                    control[k].append(rs - rb)

    def threshold_group(r) -> list[str]:
        if r["event_type"] != "threshold_crossing":
            return []
        who = "bank" if r["bank_flow"] else (r["holder_type"] or "unknown")
        strategic = who not in ("bank", "asset_manager")
        return [f"{r['direction'] or '?'}|{who}"] + (
            [f"{r['direction'] or '?'}|strategic (not bank, not asset manager)"]
            if strategic
            else []
        )

    def excess_table(group_key) -> dict:
        groups = defaultdict(lambda: defaultdict(list))
        for r in rows:
            for g in group_key(r):
                for k in WINDOWS:
                    if r[k] is not None:
                        groups[g][k].append(r[k])
        return {g: {k: excess(v, control[k]) for k, v in ks.items()} for g, ks in groups.items()}

    report = {
        "n_events_with_prices": len(rows),
        "excess_vs_control_by_event_type": excess_table(lambda r: [r["event_type"]]),
        "excess_vs_control_threshold": excess_table(threshold_group),
        "control_random_days": {k: summarise(v) for k, v in control.items()},
        "by_event_type": table(lambda r: [r["event_type"]]),
        "by_attention": table(lambda r: r["attention"].split("+")),
        "guidance_raised_small_reaction": table(
            lambda r: (
                ["raised & reaction<2%"]
                if r["event_type"] == "guidance_raised"
                and r["react_0_1"] is not None
                and r["react_0_1"] < 0.02
                else []
            )
        ),
        "threshold_by_holder": table(
            lambda r: (
                [f"{r['holder_type']}|control:{r['intends_control']}"]
                if r["event_type"] == "threshold_crossing"
                else []
            )
        ),
    }
    (d / "event_study.json").write_text(json.dumps(report, indent=1))
    (d / "control_returns.json").write_text(
        json.dumps({k: [round(x, 6) for x in v] for k, v in control.items()})
    )
    print(
        json.dumps({k: v for k, v in report.items() if k != "threshold_by_holder"}, indent=1)[:6000]
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
