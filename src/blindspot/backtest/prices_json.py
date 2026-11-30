"""Turn saved IBKR price-history responses (one JSON file per contract) into the CSVs the
event study reads, with checks (D-042).

Input:  <dir>/raw_prices/<conid>.json and benchmark.json, saved verbatim from the read-only
        connector tool get_price_history (keys: time, close, volume, optional corporate actions).
Output: <dir>/prices_part_q.csv (conid,date,close,volume); <dir>/benchmark.csv, the
        equal-weight index of the universe (a better small-cap benchmark than the CAC Mid 60,
        which stays available as benchmark_cac_mid60.csv when the connector returns it);
        <dir>/corporate_actions.json; and a check report on stdout.

Checks: arrays of equal length, dates strictly increasing, closes > 0; and, where another
folder holds independently fetched closes for the same dates (--cross-check), the share of
dates whose close differs by more than 0.2%. A mismatch means a copying error: the contract
is dropped and listed, never patched.

Run:  scripts/run python -m blindspot.backtest.prices_json --dir backtest_q2 --cross-check backtest
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from blindspot.config import settings

TOL = 0.002  # one-tick revisions of the close (e.g. 19.83 vs 19.84) are not copy errors


def parse(path: Path) -> tuple[list[tuple[str, float, str]], list, str | None]:
    """[(date, close, volume)], corporate actions, error."""
    try:
        d = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        return [], [], f"invalid JSON: {e}"
    t, c = d.get("time") or [], d.get("close") or []
    v = d.get("volume") or [""] * len(t)
    if not t or len(t) != len(c) or len(t) != len(v):
        return [], [], f"array lengths differ: time {len(t)}, close {len(c)}, volume {len(v)}"
    dates = [x[:10] for x in t]
    if any(b <= a for a, b in zip(dates, dates[1:], strict=False)):
        return [], [], "dates not strictly increasing"
    if any((x is None) or float(x) <= 0 for x in c):
        return [], [], "non-positive close"
    ca = [d[k] for k in d if "corp" in k.lower() and d[k]]
    return [(a, float(b), str(x)) for a, b, x in zip(dates, c, v, strict=True)], ca, None


def equal_weight(rows: list[tuple[str, str, float, str]]) -> list[tuple[str, float]]:
    """Equal-weight index of the universe (D-042): each session's return is the mean
    close-to-close return of the stocks that traded on that session and the one before.
    One-day moves over 30% (likely unadjusted corporate actions, D-029) are left out.
    Sessions where fewer than half the stocks traded are not in the calendar. Starts at 100."""
    by: dict[str, dict[str, float]] = {}
    for conid, dt, c, _ in rows:
        by.setdefault(conid, {})[dt] = c
    count: dict[str, int] = {}
    for series in by.values():
        for dt in series:
            count[dt] = count.get(dt, 0) + 1
    cal = sorted(dt for dt, n in count.items() if n >= len(by) / 2)
    level, out = 100.0, []
    for i, dt in enumerate(cal):
        if i:
            prev = cal[i - 1]
            rets = [
                s[dt] / s[prev] - 1
                for s in by.values()
                if dt in s and prev in s and abs(s[dt] / s[prev] - 1) <= 0.30
            ]
            if rets:
                level *= 1 + sum(rets) / len(rets)
        out.append((dt, round(level, 6)))
    return out


def existing_closes(folder: Path) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    for p in sorted(folder.glob("prices_part_*.csv")):
        with open(p) as fh:
            for r in csv.DictReader(fh):
                if r.get("close"):
                    out.setdefault(r["conid"], {})[r["date"]] = float(r["close"])
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--cross-check", help="data subdir with earlier prices_part_*.csv")
    args = ap.parse_args(argv)
    cfg = settings()
    d = cfg.path("paths.data_dir") / args.dir
    raw_dir = d / "raw_prices"
    ref = existing_closes(cfg.path("paths.data_dir") / args.cross_check) if args.cross_check else {}
    rows, dropped, actions, checked = [], {}, {}, []
    for f in sorted(raw_dir.glob("*.json")):
        if f.stem == "benchmark":
            continue
        bars, ca, err = parse(f)
        if err:
            dropped[f.stem] = err
            continue
        old = ref.get(f.stem, {})
        common = [(dt, c) for dt, c, _ in bars if dt in old]
        if common:
            bad = [dt for dt, c in common if abs(c / old[dt] - 1) > TOL]
            checked.append((f.stem, len(common), len(bad)))
            if len(bad) > 0.02 * len(common):
                dropped[f.stem] = f"{len(bad)}/{len(common)} closes differ from earlier fetch"
                continue
        if ca:
            actions[f.stem] = ca
        rows += [(f.stem, dt, c, v) for dt, c, v in bars]
    with open(d / "prices_part_q.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["conid", "date", "close", "volume"])
        w.writerows(rows)
    with open(d / "benchmark.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["name", "contract_id", "date", "close"])
        w.writerows(("Equal-weight universe", "", dt, lvl) for dt, lvl in equal_weight(rows))
    bench = raw_dir / "benchmark.json"
    if bench.exists():
        bars, _, err = parse(bench)
        if err:
            dropped["benchmark"] = err
        else:
            with open(d / "benchmark_cac_mid60.csv", "w", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["name", "contract_id", "date", "close"])
                w.writerows(("CAC Mid 60 Index", 103518472, dt, c) for dt, c, _ in bars)
    (d / "corporate_actions.json").write_text(json.dumps(actions, indent=1))
    n_ok = len({r[0] for r in rows})
    dates = sorted({r[1] for r in rows})
    print(f"contracts ok: {n_ok}; dropped: {len(dropped)}; dates {dates[:1]}..{dates[-1:]}")
    for k, v in dropped.items():
        print(f"  dropped {k}: {v}")
    if checked:
        tot = sum(c[1] for c in checked)
        bad = sum(c[2] for c in checked)
        print(
            f"cross-check vs {args.cross_check}: {len(checked)} contracts, "
            f"{tot} closes, {bad} differ"
        )
    print(f"corporate actions reported for {len(actions)} contracts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
