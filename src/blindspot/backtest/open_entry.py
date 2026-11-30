"""Can the morning run still catch part of the move by buying at the open? (D-043)

For each classified filing published before day 0's open, measure what a buyer at day 0's
opening price would have earned: open -> close of day 0, day 1 and day 5, against an
equal-weight index of the same stocks over the same span (open-to-close on day 0, then
close-to-close), minus the same measure on random days. Also the overnight gap (previous
close -> day-0 open), i.e. the part of the move a buyer at the open misses.

Timing buckets, from the time of the AMF bulk batch that carried the filing:
  in feed by 07:40:            the 07:42 morning run sees it before the 09:00 open.
  before open, feed too late:  published before the open but the batch came later (the
                               feed lags ~2 h, D-043); only a faster source could act.
Intraday filings are left out (a buyer at the open would be trading before the news).

Inputs: <events-dir>/events_classified.jsonl; <prices-dir>/prices_part_*.csv with an
`open` column; phase2/shares.csv (conid -> isin). Python only.

Run:  scripts/run python -m blindspot.backtest.open_entry --events-dir backtest
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from datetime import UTC, datetime

from blindspot.backtest.event_study import PARIS, day0_index, excess
from blindspot.config import settings

JUMP = 0.30
HORIZONS = {"open_to_close_d0": 0, "open_to_close_d1": 1, "open_to_close_d5": 5}


def load_ohlc(prices_dir, shares_csv) -> dict[str, dict[str, tuple[float, float]]]:
    """isin -> {date: (open, close)}."""
    with open(shares_csv) as fh:
        conid_isin = {r["conid"]: r["isin"] for r in csv.DictReader(fh) if r["isin"]}
    out: dict[str, dict[str, tuple[float, float]]] = defaultdict(dict)
    for p in sorted(prices_dir.glob("prices_part_*.csv")):
        with open(p) as fh:
            for r in csv.DictReader(fh):
                isin = conid_isin.get(r["conid"])
                if isin and r.get("open") and r.get("close"):
                    out[isin][r["date"]] = (float(r["open"]), float(r["close"]))
    return out


def load_opens_json(opens_dir, shares_csv, closes_csv) -> tuple[dict, list[str]]:
    """isin -> {date: (open, close)} from verbatim connector responses (time/open/close).
    A stock is kept only if its arrays line up and its closes match the earlier,
    independently fetched closes in `closes_csv` (proves the dates are aligned)."""
    with open(shares_csv) as fh:
        conid_isin = {r["conid"]: r["isin"] for r in csv.DictReader(fh) if r["isin"]}
    ref: dict[str, dict[str, float]] = defaultdict(dict)
    with open(closes_csv) as fh:
        for r in csv.DictReader(fh):
            ref[r["conid"]][r["date"]] = float(r["close"])
    out: dict[str, dict[str, tuple[float, float]]] = {}
    problems = []
    for f in sorted(opens_dir.glob("*.json")):
        d = json.loads(f.read_text())
        t, o, c = d.get("time") or [], d.get("open") or [], d.get("close") or []
        if not t or not (len(t) == len(o) == len(c)):
            problems.append(f"{f.stem}: array lengths differ")
            continue
        bars = {x[:10]: (float(a), float(b)) for x, a, b in zip(t, o, c, strict=True)}
        common = [dt for dt in bars if dt in ref[f.stem]]
        bad = [dt for dt in common if abs(bars[dt][1] / ref[f.stem][dt] - 1) > 0.002]
        if not common or len(bad) > 0.02 * len(common):
            problems.append(f"{f.stem}: {len(bad)}/{len(common)} closes differ from prices_part")
            continue
        if f.stem in conid_isin:
            out[conid_isin[f.stem]] = bars
    return out, problems


def index_legs(bench_csv) -> tuple[list[str], dict, dict, dict]:
    """Benchmark legs from a close-only index (used when only some stocks have opens): the
    day-0 open->close leg is taken as the index's close-to-close move and the gap as zero
    (the equal-weight gap averages ~0; checked on Q3, D-043)."""
    with open(bench_csv) as fh:
        lv = {r["date"]: float(r["close"]) for r in csv.DictReader(fh) if r.get("close")}
    cal = sorted(lv)
    cc = {d: (lv[d] / lv[cal[i - 1]] - 1 if i else 0.0) for i, d in enumerate(cal)}
    return cal, dict(cc), cc, {d: 0.0 for d in cal}


def ew_legs(px: dict[str, dict[str, tuple[float, float]]]) -> tuple[list[str], dict, dict, dict]:
    """Calendar and equal-weight means per session: open->close, close->close, gap."""
    count: dict[str, int] = defaultdict(int)
    for s in px.values():
        for d in s:
            count[d] += 1
    cal = sorted(d for d, n in count.items() if n >= len(px) / 2)
    oc, cc, gap = {}, {}, {}
    for i, d in enumerate(cal):
        o_c, c_c, g = [], [], []
        for s in px.values():
            if d not in s:
                continue
            o, c = s[d]
            if abs(c / o - 1) <= JUMP:
                o_c.append(c / o - 1)
            if i and cal[i - 1] in s:
                pc = s[cal[i - 1]][1]
                if abs(c / pc - 1) <= JUMP:
                    c_c.append(c / pc - 1)
                if abs(o / pc - 1) <= JUMP:
                    g.append(o / pc - 1)
        oc[d] = sum(o_c) / len(o_c) if o_c else 0.0
        cc[d] = sum(c_c) / len(c_c) if c_c else 0.0
        gap[d] = sum(g) / len(g) if g else 0.0
    return cal, oc, cc, gap


def measures(series, dates, i0, oc, cc, gap) -> dict[str, float | None]:
    """Excess vs the equal-weight index for a buyer at day-0 open; None if out of range or
    the span holds a >30% one-day move (possible unadjusted corporate action)."""
    out: dict[str, float | None] = {}
    o0 = series[dates[i0]][0]
    prev_c = series[dates[i0 - 1]][1] if i0 >= 1 else None
    out["gap_missed"] = (
        (o0 / prev_c - 1) - gap[dates[i0]] if prev_c and abs(o0 / prev_c - 1) <= JUMP else None
    )
    for name, k in HORIZONS.items():
        j = i0 + k
        if j >= len(dates):
            out[name] = None
            continue
        closes = [series[dates[x]][1] for x in range(i0, j + 1)]
        if abs(closes[0] / o0 - 1) > JUMP or any(
            abs(b / a - 1) > JUMP for a, b in zip(closes, closes[1:], strict=False)
        ):
            out[name] = None
            continue
        bench = 1 + oc[dates[i0]]
        for x in range(i0 + 1, j + 1):
            bench *= 1 + cc[dates[x]]
        out[name] = (closes[-1] / o0 - 1) - (bench - 1)
    return out


def batch_time(batch: str) -> datetime:
    """DILA batch names carry their UTC time: amf-gz_DDMMYYYY_HHMM.tar.gz."""
    _, d, hm = batch.replace(".tar.gz", "").split("_")
    return datetime.strptime(d + hm, "%d%m%Y%H%M").replace(tzinfo=UTC)


def bucket(published: str, batch: str | None, day0: str) -> str | None:
    """'in feed by 07:40' if the AMF bulk batch holding the filing was out by 07:40 Paris on
    day 0 (the morning run can act at the open); 'before open, feed too late' otherwise."""
    t = datetime.fromisoformat(published).astimezone(PARIS)
    if t.date().isoformat() == day0 and (t.hour, t.minute) >= (9, 0):
        return None  # intraday: the open comes before the news
    if not batch:
        return None
    ready = batch_time(batch).astimezone(PARIS)
    cutoff = datetime.fromisoformat(day0).replace(hour=7, minute=40, tzinfo=PARIS)
    return "in feed by 07:40" if ready <= cutoff else "before open, feed too late"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--events-dir", default="backtest")
    ap.add_argument("--prices-dir", default="backtest")
    ap.add_argument("--opens-json", help="data subdir with verbatim time/open/close JSON files")
    ap.add_argument("--index-bench", help="close-only index CSV (data-relative) for the legs")
    ap.add_argument("--out", default="open_entry.json")
    args = ap.parse_args(argv)
    cfg = settings()
    data = cfg.path("paths.data_dir")
    from blindspot.situations.parse import load_events

    shares = data / "phase2" / "shares.csv"
    if args.opens_json:
        closes = next((data / args.prices_dir).glob("prices_part_*.csv"))
        px, problems = load_opens_json(data / args.opens_json, shares, closes)
        for p in problems:
            print("dropped", p)
    else:
        px = load_ohlc(data / args.prices_dir, shares)
    if args.index_bench:
        cal, oc, cc, gap = index_legs(data / args.index_bench)
    else:
        cal, oc, cc, gap = ew_legs(px)
    calset = set(cal)
    events = load_events(data / args.events_dir / "events_classified.jsonl")
    with open(data / args.events_dir / "events.csv") as fh:
        batch_of = {r["uid"]: r["batch"] for r in csv.DictReader(fh)}
    rows = []
    for e in events:
        s = px.get(e["isin"])
        if not s:
            continue
        dates = sorted(d for d in s if d in calset)
        i0 = day0_index(e["published"], dates)
        if i0 is None or i0 == 0:
            continue
        b = bucket(e["published"], batch_of.get(e["uid"]), dates[i0])
        if b is None:
            continue
        rows.append(
            {
                "event_type": e["event_type"],
                "bucket": b,
                "isin": e["isin"],
                "name": e["name"],
                "day0": dates[i0],
            }
            | measures(s, dates, i0, oc, cc, gap)
        )
    uniq: dict[tuple, dict] = {}  # one per issuer, type and day 0 (D-043)
    for r in rows:
        uniq.setdefault((r["isin"], r["event_type"], r["day0"]), r)
    rows = list(uniq.values())
    control: dict[str, list[float]] = defaultdict(list)
    for s in px.values():
        dates = sorted(d for d in s if d in calset)
        for i0 in range(1, len(dates), 3):
            for k, v in measures(s, dates, i0, oc, cc, gap).items():
                if v is not None:
                    control[k].append(v)
    keys = ["gap_missed", *HORIZONS]
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        groups[f"{r['event_type']} | {r['bucket']}"].append(r)
        groups[f"ALL | {r['bucket']}"].append(r)
    report = {
        "n_rows": len(rows),
        "control_mean_pct": {k: round(sum(v) / len(v) * 100, 2) for k, v in control.items() if v},
        "groups": {
            g: {k: excess([r[k] for r in rs if r[k] is not None], control[k]) for k in keys}
            for g, rs in sorted(groups.items())
        },
    }
    out = data / args.events_dir / args.out
    out.write_text(json.dumps(report, indent=1))
    print(f"{len(rows)} filings published before the open; written {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
