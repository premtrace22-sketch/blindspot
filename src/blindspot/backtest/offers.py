"""Deal-by-deal check of the offer engine (D-044): what did a buyer earn after a French
takeover offer was announced?

For each target with cash-offer filings in the event folders: the first filing with a
parsable, plausible cash price is the announcement. Python computes the premium over the
last close before it, the spread left at the close of day 0 (a buyer acting on the morning
digest), any later price increase (bump), and the return from that entry to the latest close
(or the last close before the shares stopped trading), raw and vs the equal-weight index.
"Tender value" = final offer price / entry - 1 for a holder who tendered.

No statistics: a dozen deals is a case table. Python only; prices are never invented
(missing = blank + reason).

Run:  scripts/run python -m blindspot.backtest.offers
Writes docs/research/offers.md and data/offers.csv.
"""

from __future__ import annotations

import csv
import re
from collections import defaultdict
from datetime import date

from blindspot.backtest.event_study import day0_index, load_benchmark, load_prices
from blindspot.config import settings
from blindspot.situations.parse import euros, load_events

DIRS = ("backtest_q2", "backtest", "seed_new", "daily")
PRICE_DIR = "backtest_q2"  # 151 stocks, 19 May - 30 Nov 2026 closes + equal-weight index
PARTIAL = ("rachat", "buyback", "opra", "partiel", "partial")
NON_CASH = ("échange", "echange", "exchange", "fusion", "merger", "x new", "actions nouvelles")


def is_self_tender(company: str, evs: list[dict]) -> bool:
    """Offeror is the target itself (e.g. "Unify Group" offering for UNIFY GROUP shares).
    Full-name match, so a parent with a similar name ("North Atlantic France" for NORTH
    ATLANTIC ENERGIES) is not mistaken for a buyback."""

    def norm(x: str) -> str:
        x = re.sub(r"[^a-z0-9 ]", " ", x.lower())
        return " ".join(w for w in x.split() if w not in ("sa", "se", "sas", "group", "groupe"))

    target = norm(company)
    return bool(target) and any(
        norm(((e.get("offer") or {}).get("offeror")) or "") == target for e in evs
    )


def collect(data) -> dict[str, list[dict]]:
    by: dict[str, list[dict]] = defaultdict(list)
    seen = set()
    for sub in DIRS:
        f = data / sub / "events_classified.jsonl"
        if not f.exists():
            continue
        for e in load_events(f):
            if e["event_type"] != "takeover_offer" and not e["type_code"].startswith("009"):
                continue
            if e["uid"] in seen:
                continue
            seen.add(e["uid"])
            by[e["isin"]].append(e)
    return by


def main() -> int:
    cfg = settings()
    data = cfg.path("paths.data_dir")
    px = load_prices(data / PRICE_DIR)
    bench = load_benchmark(data / PRICE_DIR)
    rows = []
    for isin, evs in collect(data).items():
        evs.sort(key=lambda e: e["published"])
        name = evs[0]["name"]
        series = px.get(isin, {})
        dates = sorted(d for d in series if d in bench)
        kinds = " ".join(((e.get("offer") or {}).get("kind_as_written") or "") for e in evs).lower()
        prices_txt = " ".join(((e.get("offer") or {}).get("price_as_written") or "") for e in evs)
        note = ""
        if any(w in kinds for w in PARTIAL):
            note = "partial/buyback offer: not an arbitrage on all shares"
        elif any(w in (kinds + " " + prices_txt).lower() for w in NON_CASH):
            note = "share exchange or merger: needs the acquirer's price, not computed"
        if not dates:
            rows.append({"company": name, "isin": isin, "note": note or "no prices on file"})
            continue
        offers = []  # (published, price, day-0 index) plausible cash prices in order
        implausible: list[str] = []
        for e in evs:
            p = euros((e.get("offer") or {}).get("price_as_written"))
            if p is None:
                continue
            i0 = day0_index(e["published"], dates)
            if i0 is None or i0 == 0:
                continue
            ref = series[dates[i0 - 1]]
            if not (-0.40 <= p / ref - 1 <= 1.50):
                implausible.append(f"{p} vs {ref} close on {e['published'][:10]}")
                continue
            offers.append((e["published"], p, i0))
        if not note and is_self_tender(name, evs):
            note = "the company buying back its own shares (partial, pro rata): not an arbitrage"
        if note or not offers:
            why = note or (
                "parsed price(s) implausible, check by hand: " + "; ".join(implausible)
                if implausible
                else "no parsable cash offer price"
            )
            rows.append({"company": name, "isin": isin, "note": why})
            continue
        first_pub, p0, i0 = offers[0]
        final = max(p for _, p, _ in offers)
        bump_pub = next((pub for pub, p, _ in offers if p > p0), None)
        pre, entry = series[dates[i0 - 1]], series[dates[i0]]
        last_i = len(dates) - 1
        held = last_i - i0
        ret = series[dates[last_i]] / entry - 1
        bret = bench[dates[last_i]] / bench[dates[i0]] - 1
        rows.append(
            {
                "company": name,
                "isin": isin,
                "announced": first_pub[:10],
                "offer_eur": p0,
                "premium_vs_prior_close_pct": round((p0 / pre - 1) * 100, 1),
                "day0_close": entry,
                "spread_at_entry_pct": round((p0 / entry - 1) * 100, 1),
                "final_offer_eur": final,
                "bump": f"{bump_pub[:10]} (+{(final / p0 - 1) * 100:.1f}%)" if bump_pub else "",
                "last_date": dates[last_i],
                "sessions_held": held,
                "return_to_last_close_pct": round(ret * 100, 1),
                "vs_index_pct": round((ret - bret) * 100, 1),
                "tender_value_pct": round((final / entry - 1) * 100, 1),
                "note": "",
            }
        )
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(data / "offers.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    done = [r for r in rows if not r.get("note")]
    done.sort(key=lambda r: r["announced"])
    out = [
        f"# Offers on French targets, Jun–Nov 2026 · {date.today().isoformat()}",
        "",
        "Entry = close of the first session the first filing on file could trade (a buyer "
        "acting on the morning digest); a premium of only a few percent means the deal was "
        "announced before June. Return to the latest close on file (30 Nov 2026, or the last "
        "close before the shares stopped trading). Tender value = final offer / entry − 1. "
        "Generated by `blindspot.backtest.offers`; do not edit.",
        "",
        "| Target | First filing on file | Offer € | Premium | Spread at entry | Bump | Sessions | "
        "Return | vs index | Tender value |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in done:
        out.append(
            f"| {r['company']} | {r['announced']} | {r['offer_eur']:g} | "
            f"{r['premium_vs_prior_close_pct']:+.1f}% | {r['spread_at_entry_pct']:+.1f}% | "
            f"{r['bump'] or '–'} | {r['sessions_held']} | {r['return_to_last_close_pct']:+.1f}% | "
            f"{r['vs_index_pct']:+.1f}% | {r['tender_value_pct']:+.1f}% |"
        )
    out += ["", "Not computed:"] + [f"- {r['company']}: {r['note']}" for r in rows if r.get("note")]
    (cfg.root / "docs" / "research" / "offers.md").write_text("\n".join(out) + "\n")
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
