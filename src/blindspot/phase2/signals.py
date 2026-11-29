"""Phase 2 simple signals (D-021) and the 15 + 10 selection.

Signals, all within the lookback window:
  guidance_raised_flat  guidance raised and price within +/- flat_pct since the day before
  guidance_raised       guidance raised (price moved more than flat_pct)
  sales_acceleration    stated sales growth for the period > stated growth for the prior one
  buyback               new programme announced, or own-share purchases reported (AMF 013)
  insider_buying        pending: no documented AMF feed (D-022)
Price reaction: data/phase2/event_prices.txt (conid-free: isin|event_date|close_before|close_now)
filled from IBKR for the names with a raise.

Run:  scripts/run python -m blindspot.phase2.signals
"""

from __future__ import annotations

import csv
import json
import re

from blindspot.config import settings

OWN_SHARE_CODES = {"013001", "013002", "013003", "013004", "013005", "013006", "013007"}
POINTS = {"guidance_raised_flat": 3, "guidance_raised": 1, "sales_acceleration": 2, "buyback": 1}
_PCT = re.compile(r"([+\-−–]?)\s*(\d+(?:[.,]\d+)?)\s*%")


def pct(text: str | None) -> float | None:
    """'+12,4 %' -> 12.4 ; '-3.1%' -> -3.1 ; None if no percentage is written."""
    if not text:
        return None
    m = _PCT.search(text)
    if not m:
        return None
    sign = -1.0 if m.group(1) in ("-", "−", "–") else 1.0
    return sign * float(m.group(2).replace(",", "."))


def main() -> int:
    cfg = settings()
    d = cfg.path("paths.data_dir") / "phase2"
    flat_pct = float(cfg.get("signals.flat_price_pct"))
    with open(d / "caps.csv") as fh:
        cands = {r["isin"]: r for r in csv.DictReader(fh) if r["passes"] == "True"}
    with open(d / "events.csv") as fh:
        events = list(csv.DictReader(fh))
    classified = [
        json.loads(ln) for ln in (d / "events_classified.jsonl").read_text().splitlines() if ln
    ]
    prices = {}
    pf = d / "event_prices.txt"
    if pf.exists():
        for ln in pf.read_text().splitlines():
            if ln and not ln.startswith("#"):
                isin, ev_date, before, now = ln.split("|")
                prices[(isin, ev_date)] = (float(before), float(now))
    prescore = {}
    if (d / "prescore.csv").exists():
        with open(d / "prescore.csv") as fh:
            prescore = {r["isin"]: r for r in csv.DictReader(fh)}

    out = {}
    for isin, c in cands.items():
        out[isin] = {
            "isin": isin,
            "name": c["name"],
            "market": c["mic"],
            "mcap_eur_m": c["mcap_eur_m"],
            "liquidity_band_usd": c["band"],
            "exclusion_flag": c["exclusion_category"],
            "signals": [],
            "evidence": [],
            "points": 0,
            "insider_buying": "pending (D-022)",
            "prescore_best_lens": prescore.get(isin, {}).get("best_lens", ""),
            "prescore_best": prescore.get(isin, {}).get("best_score", ""),
        }
    for e in events:
        if e["isin"] in out and e["type_code"] in OWN_SHARE_CODES:
            o = out[e["isin"]]
            if "buyback" not in o["signals"]:
                o["signals"].append("buyback")
                o["evidence"].append(
                    f"own-share purchases filed {e['published'][:10]} [{e['title'][:60]}]"
                )
    for r in classified:
        o = out.get(r["isin"])
        if o is None:
            continue
        g = r.get("guidance") or {}
        if g.get("direction") == "raised":
            ev_date = r["published"][:10]
            px = prices.get((r["isin"], ev_date))
            move = (px[1] / px[0] - 1) * 100 if px else None
            sig = (
                "guidance_raised_flat"
                if move is not None and abs(move) <= flat_pct
                else "guidance_raised"
            )
            if sig not in o["signals"]:
                o["signals"].append(sig)
                o["evidence"].append(
                    f"guidance raised {ev_date}: {g.get('metric') or ''} {g.get('period') or ''}"
                    f" -> {g.get('new_target_as_written') or ''}; price since "
                    f'{"n/a" if move is None else f"{move:+.1f}%"} "{(g.get("quote") or "")[:120]}"'
                )
        s = r.get("sales") or {}
        cur = pct(s.get("organic_growth_as_written")) or pct(s.get("growth_as_written"))
        prev = pct(s.get("previous_period_growth_as_written"))
        if (
            cur is not None
            and prev is not None
            and cur > prev
            and "sales_acceleration" not in o["signals"]
        ):
            o["signals"].append("sales_acceleration")
            o["evidence"].append(
                f"sales growth {cur:+.1f}% vs {prev:+.1f}% prior "
                f'({s.get("period") or ""}) "{(s.get("quote") or "")[:100]}"'
            )
        if r.get("new_buyback_programme") and "buyback" not in o["signals"]:
            o["signals"].append("buyback")
            o["evidence"].append(f"new buyback programme {r['published'][:10]}")
    for o in out.values():
        o["points"] = sum(POINTS[s] for s in o["signals"])
    ranked = sorted(
        out.values(),
        key=lambda o: (-o["points"], -(float(o["prescore_best"]) if o["prescore_best"] else -1)),
    )
    n_watch = int(cfg.get("universe.watchlist_size"))
    n_bench = int(cfg.get("universe.bench_size"))
    for i, o in enumerate(ranked):
        o["rank"] = i + 1
        o["list"] = "watchlist" if i < n_watch else "bench" if i < n_watch + n_bench else ""
        o["signals"] = ", ".join(o["signals"])
        o["evidence"] = " | ".join(o["evidence"])
    fields = [
        "rank",
        "list",
        "name",
        "isin",
        "market",
        "mcap_eur_m",
        "liquidity_band_usd",
        "points",
        "signals",
        "evidence",
        "insider_buying",
        "prescore_best_lens",
        "prescore_best",
        "exclusion_flag",
    ]
    with open(d / "universe_fr.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(ranked)
    for o in ranked[: n_watch + n_bench]:
        print(f"{o['rank']:>2} {o['list']:9s} {o['name'][:28]:28s} {o['points']} {o['signals']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
