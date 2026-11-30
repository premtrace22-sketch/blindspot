"""Situation detectors (strategy v3, France only). Python decides; the LLM only extracted facts.

Inputs:  <events_dir>/events_classified.jsonl (classify.py output),
         backtest price CSVs (isin -> date -> close), phase2/caps.csv (size, liquidity).
Output:  <events_dir>/situations.csv and docs/SITUATIONS.md (the board you judge).

Detectors (each returns zero or more situations):
  offer           public offer: spread to current price, squeeze-out intent, expert range
  control_creep   threshold crossings: majority holder climbing, 25-30% zone, control intent,
                  activist or strategic entry
  capital         rights issues / placements / refinancings / restructurings (credit review)
  forced_flow     listing changes, accelerated placements
  quiet_upgrade   guidance raised with low attention (evening/Friday/buried) + small reaction
Run:  scripts/run python -m blindspot.situations.detect --events backtest
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime
from zoneinfo import ZoneInfo

from blindspot.backtest.event_study import day0_index, load_prices
from blindspot.config import settings
from blindspot.situations.parse import amount_with_currency, euro_range, euros, percent
from blindspot.sources.ecb import rates as ecb_rates
from blindspot.sources.ecb import to_eur

PARIS = ZoneInfo("Europe/Paris")


@dataclass
class Situation:
    company: str
    isin: str
    kind: str
    date: str
    priority: str  # A = look now, B = worth a look, C = monitor
    headline: str
    facts: dict = field(default_factory=dict)
    why: str = ""
    check: list[str] = field(default_factory=list)
    source_uid: str = ""
    source_sha256: str = ""


def last_close(px: dict[str, float]) -> tuple[str, float] | None:
    if not px:
        return None
    d = max(px)
    return d, px[d]


CLOSED_WORDS = (
    "résultat",
    "resultat",
    "result of",
    "results of",
    "clôture",
    "closing",
    "mise en œuvre du retrait",
    "implementation of the squeeze",
)
PARTIAL_WORDS = ("rachat", "buyback", "opra", "share repurchase", "réduction de capital")


def detect_offers(evs, prices, look_now_spread: float = 4.0) -> list[Situation]:
    out = []
    latest: dict[str, dict] = {}
    for e in evs:
        if e["event_type"] == "takeover_offer" and (
            e["isin"] not in latest or e["published"] > latest[e["isin"]]["published"]
        ):
            latest[e["isin"]] = e
    for isin, e in latest.items():
        o = e.get("offer") or {}
        title = (e.get("title") or "").lower()
        kind_txt = (o.get("kind_as_written") or "").lower() + " " + title
        closed = any(k in title for k in CLOSED_WORDS)
        partial = any(k in kind_txt for k in PARTIAL_WORDS)
        price = euros(o.get("price_as_written"))
        lc = last_close(prices.get(isin, {}))
        spread = (price / lc[1] - 1) * 100 if price and lc else None
        er = euro_range(o.get("expert_value_as_written"))
        so = o.get("squeeze_out_intended")
        prio = "B"
        why = "Public offer: return is the spread to the offer price, plus bump optionality."
        if spread is not None and not -40 <= spread <= 150:
            prio = "B"
            why = (
                f"Offer terms unclear: parsed price {price} vs close {lc[1] if lc else None} "
                "(implausible spread). Check the filing; possibly a dividend, an exchange "
                "ratio or a misread figure."
            )
            spread = None
        if spread is not None and spread >= look_now_spread:
            prio = "A"
            why = f"Price is {spread:.1f}% below the offer: arbitrage spread."
        elif spread is not None and abs(spread) < 0.25:
            why = "Trades at the offer price: no spread left; only a bump would pay."
        elif spread is not None and spread > 0:
            why = (
                f"Price is {spread:.1f}% below the offer: thin spread (median at entry in "
                "Jun-Nov 2026 was 1.4%); worth it only with bump optionality (D-044)."
            )
        elif spread is not None and spread <= 0:
            why = (
                f"Trades {-spread:.1f}% ABOVE the offer: the market expects a higher price "
                "(bump or counter-bid). Buying is a bet on that, with downside to the offer "
                "price or below if the deal fails."
            )
        if er and price and er[1] > price * 1.02:
            prio = "A"
            why += f" Expert range top ({er[1]:.2f}) is above the offer: grounds for a bump."
        if so == "yes":
            why += " Squeeze-out intended: offeror needs 90%, holdouts have leverage."
        if partial:
            prio = "B"
            why = (
                "Partial buyback offer: the gap to the offer price is NOT an arbitrage spread. "
                "Return depends on the pro-rata fill and where the stock trades after the cash "
                "leaves (see the Belgrano red-team brief)."
            )
        if closed:
            prio = "C"
            why = "Offer period closed (latest filing reports results/closing). " + why
        out.append(
            Situation(
                e["name"],
                isin,
                "offer",
                e["published"][:10],
                prio,
                e["headline"],
                {
                    "offeror": o.get("offeror"),
                    "kind": o.get("kind_as_written"),
                    "offer_price_eur": price,
                    "last_close": lc[1] if lc else None,
                    "last_close_date": lc[0] if lc else None,
                    "spread_pct": round(spread, 2) if spread is not None else None,
                    "premium_as_written": o.get("premium_as_written"),
                    "expert_range_eur": er,
                    "squeeze_out_intended": so,
                },
                why,
                [
                    "Offer timetable (AMF conformity, closing, reopening) and conditions",
                    "Offeror's current stake vs 90% squeeze-out threshold",
                    "Independent expert report: method, range, peer multiples",
                    "Minority contest (CIAM/activists) or appeal risk; downside if offer fails",
                ],
                e["uid"],
                e.get("sha256", ""),
            )
        )
    return out


BANK_HOLDERS = (
    "goldman",
    "morgan stanley",
    "jp morgan",
    "jpmorgan",
    "bank of america",
    "bofa",
    "citigroup",
    "citi ",
    "ubs",
    "barclays",
    "société générale",
    "societe generale",
    "bnp paribas sa",
    "bnp paribas s.a",
    "deutsche bank",
    "hsbc",
    "natixis",
    "credit suisse",
    "nomura",
    "jefferies",
    "merrill",
)


def is_bank_flow(holder: str | None) -> bool:
    """Investment banks cross thresholds through hedging/stock lending: not stake-building.
    Matched with dots and spaces removed, so "J.P. Morgan Chase & Co." is caught (D-042)."""
    h = (holder or "").lower().replace(".", "")
    if "développement" in h or "developpement" in h or "asset management" in h:
        return False
    return any(
        re.search(r"\b" + re.escape(b.replace(".", "").strip()) + r"\b", h)
        for b in (*BANK_HOLDERS, "bnp paribas")
    )


def detect_control(evs, prices) -> list[Situation]:
    by_isin = defaultdict(list)
    for e in evs:
        t = e.get("threshold") or {}
        if (
            e["event_type"] == "threshold_crossing"
            and t.get("direction") == "up"
            and not is_bank_flow(t.get("holder"))
        ):
            by_isin[e["isin"]].append(e)
    out = []
    for isin, items in by_isin.items():
        items.sort(key=lambda x: x["published"])
        e = items[-1]
        t = e["threshold"]
        stake = percent(t.get("new_stake_as_written"))
        htype = t.get("holder_type") or "other"
        flags, prio = [], "C"
        if stake is not None and stake >= 90 and htype != "asset_manager":
            flags.append(
                f"holder at {stake:.1f}%: squeeze-out threshold reached; exit is at the "
                "offer/expert price, little upside unless contested"
            )
            prio = "B"
        elif stake is not None and stake >= 80 and htype != "asset_manager":
            flags.append(f"controlling holder at {stake:.1f}%: squeeze-out (90%) within reach")
            prio = "A"
        elif stake is not None and stake >= 50 and htype != "asset_manager":
            flags.append(f"majority holder rising to {stake:.1f}%")
            prio = "B"
        if stake is not None and 25 <= stake < 30:
            flags.append(f"{stake:.1f}%: just under the 30% mandatory-bid threshold")
            prio = min(prio, "B")
        if t.get("intends_control") == "yes":
            flags.append("declared intent to acquire control")
            prio = "A"
        if htype == "activist_or_hedge_fund":
            flags.append("activist/hedge fund entry")
            prio = min(prio, "B")
        if htype == "industrial_or_strategic" and prio == "C":
            flags.append("strategic holder building a stake")
            prio = "B"
        if t.get("intends_more_buying") == "yes":
            flags.append("says it may keep buying")
        if not flags and htype != "asset_manager":
            # D-042: no drift after generic crossings in Jun-Aug or Sep-Nov 2026 (any holder)
            flags.append("upward crossing, no other trigger: monitor (no drift in backtests)")
            prio = "C"
        if not flags:
            continue
        out.append(
            Situation(
                e["name"],
                isin,
                "control_creep",
                e["published"][:10],
                prio,
                e["headline"],
                {
                    "holder": t.get("holder"),
                    "holder_type": htype,
                    "stake_pct": stake,
                    "intends_control": t.get("intends_control"),
                    "intends_more_buying": t.get("intends_more_buying"),
                    "intends_board_seats": t.get("intends_board_seats"),
                    "crossings_in_window": len(items),
                },
                "; ".join(flags),
                [
                    "Full declaration of intent (next 6 months) on the AMF notice",
                    "Who else holds blocks; free float left; concert parties",
                    "Valuation vs likely offer premium (French delisting premia)",
                    "Liquidity: can a 1-day-volume position be built before news?",
                ],
                e["uid"],
                e.get("sha256", ""),
            )
        )
    return out


def detect_capital(evs) -> list[Situation]:
    out = []
    for e in evs:
        if e["event_type"] not in ("capital_increase", "refinancing_restructuring"):
            continue
        c = e.get("capital") or {}
        kind = (c.get("kind_as_written") or "").lower()
        forced = any(k in kind for k in ("accéléré", "accelerated", "abb", "bookbuild"))
        out.append(
            Situation(
                e["name"],
                e["isin"],
                "forced_flow" if forced else "warning_dilution",
                e["published"][:10],
                "B" if forced else "W",
                e["headline"],
                {
                    "kind": c.get("kind_as_written"),
                    "discount_as_written": c.get("discount_as_written"),
                    "discount_pct": percent(c.get("discount_as_written")),
                    "amount_as_written": c.get("amount_as_written"),
                },
                "Discounted placement: possible post-placement reversal."
                if forced
                else "WARNING (D-042): after capital raises these stocks fell a further "
                "~4% vs random days over days 2-5, in both Jun-Aug and Sep-Nov 2026. "
                "Do not buy into the first week; the longer drift was not consistent.",
                [
                    "Use of proceeds; pro-forma net debt and maturities",
                    "Who is selling / subscribing; lock-ups",
                    "Post-deal equity value vs scenarios (your credit view)",
                ],
                e["uid"],
                e.get("sha256", ""),
            )
        )
    return out


def detect_listing(evs) -> list[Situation]:
    return [
        Situation(
            e["name"],
            e["isin"],
            "forced_flow",
            e["published"][:10],
            "B",
            e["headline"],
            {},
            "Listing/index change: possible non-economic selling.",
            ["Effective date; which funds must sell", "Volume vs typical days"],
            e["uid"],
            e.get("sha256", ""),
        )
        for e in evs
        if e["event_type"] == "listing_change"
    ]


def detect_orders(evs, prices, caps) -> list[Situation]:
    """Customer orders/contracts large relative to market cap (Python ratio)."""
    out = []
    for e in evs:
        if e["event_type"] != "contract_or_order":
            continue
        o = e.get("order") or {}
        raw_amt, ccy = amount_with_currency(o.get("amount_as_written"))
        amt = raw_amt
        if raw_amt is not None and ccy != "EUR":
            try:
                amt = to_eur(raw_amt, ccy, ecb_rates(settings()))
            except Exception:  # noqa: BLE001 - no FX: leave the order unsized
                amt = None
        mcap = caps.get(e["isin"], {}).get("mcap_eur_m")
        mcap = float(mcap) * 1e6 if mcap else None
        ratio = amt / mcap if amt and mcap else None
        firm = (
            "potenti" not in (o.get("firmness_as_written") or "").lower()
            and "potenti" not in (o.get("amount_as_written") or "").lower()
        )
        if ratio is None or ratio < 0.05:
            continue
        # D-042: orders were priced on day 0-1 in both quarters (+2.9%), no drift after
        prio = "B" if ratio >= 0.10 and firm else "C"
        out.append(
            Situation(
                e["name"],
                e["isin"],
                "big_order",
                e["published"][:10],
                prio,
                e["headline"],
                {
                    "customer": o.get("customer"),
                    "amount_eur": round(amt) if amt else None,
                    "amount_as_written": o.get("amount_as_written"),
                    "currency": ccy,
                    "order_to_mcap_pct": round(ratio * 100, 1),
                    "duration": o.get("duration_as_written"),
                    "firmness": o.get("firmness_as_written"),
                    "quote": e.get("quote"),
                },
                f"Order worth {ratio:.0%} of market cap"
                + ("" if firm else " (potential/conditional)")
                + ".",
                [
                    "Margin profile of the contract (revenue is not profit)",
                    "Firm vs framework/conditional; delivery schedule",
                    "Price reaction so far vs order size; dilution needs to fund it",
                ],
                e["uid"],
                e.get("sha256", ""),
            )
        )
    return out


def detect_promotional(evs) -> list[Situation]:
    """Issuers with many promotional releases underperformed (-3% vs control over 20 days)."""
    by = defaultdict(list)
    for e in evs:
        if e["event_type"] in ("other", "product_or_regulatory_milestone"):
            by[e["isin"]].append(e)
    out = []
    for isin, items in by.items():
        if len(items) >= 6:
            e = sorted(items, key=lambda x: x["published"])[-1]
            out.append(
                Situation(
                    e["name"],
                    isin,
                    "warning_promotional",
                    e["published"][:10],
                    "W",
                    f"{len(items)} promotional releases in the window",
                    {"promotional_releases": len(items)},
                    "WARNING (D-033): serial promotional newsflow underperformed in the backtest.",
                    ["Is there real revenue behind the announcements?"],
                    e["uid"],
                    e.get("sha256", ""),
                )
            )
    return out


def detect_quiet_upgrades(evs, prices, max_reaction_pct: float) -> list[Situation]:
    out = []
    for e in evs:
        if e["event_type"] != "guidance_raised":
            continue
        t = datetime.fromisoformat(e["published"]).astimezone(PARIS)
        friday_eve = t.weekday() == 4 and (t.hour, t.minute) >= (17, 30)
        buried = not e.get("headline_has_key_fact", True)
        series = prices.get(e["isin"], {})
        dates = sorted(series)
        i0 = day0_index(e["published"], dates) if dates else None
        reaction = None
        if i0 and i0 + 1 < len(dates):
            reaction = (series[dates[i0 + 1]] / series[dates[i0 - 1]] - 1) * 100
        lc = last_close(series)
        since = (lc[1] / series[dates[i0 - 1]] - 1) * 100 if i0 and lc else None
        low_attention = friday_eve or buried
        if reaction is None or reaction > max_reaction_pct:
            continue
        out.append(
            Situation(
                e["name"],
                e["isin"],
                "quiet_upgrade",
                e["published"][:10],
                "C",  # D-033: upgrades are priced on day 0-1; monitor only ({low_attention})
                e["headline"],
                {
                    "reaction_2d_pct": round(reaction, 2),
                    "since_news_pct": round(since, 2) if since is not None else None,
                    "friday_evening": friday_eve,
                    "buried": buried,
                    "quote": e.get("quote"),
                },
                "Upgrade with a small price reaction"
                + (" and low attention." if low_attention else "."),
                [
                    "Was the upgrade already expected (prior comments, consensus if any)?",
                    "Size of the upgrade vs market cap (EUR of extra profit)",
                    "Next catalyst date",
                ],
                e["uid"],
                e.get("sha256", ""),
            )
        )
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", default="backtest", help="data subdir with events_classified")
    args = ap.parse_args(argv)
    cfg = settings()
    d = cfg.path("paths.data_dir")
    evs = [
        json.loads(x)
        for x in (d / args.events / "events_classified.jsonl").read_text().splitlines()
        if x
    ]
    prices = load_prices(d / "backtest")
    latest = d / "daily" / "prices_latest.csv"  # isin,date,close from the scheduled session
    if latest.exists():
        with open(latest) as fh:
            for r in csv.DictReader(fh):
                if r.get("isin") and r.get("close"):
                    prices.setdefault(r["isin"], {})[r["date"]] = float(r["close"])
    with open(d / "phase2" / "caps.csv") as fh:
        caps = {r["isin"]: r for r in csv.DictReader(fh)}  # loaded before detectors
    sits = (
        detect_offers(evs, prices, float(cfg.get("strategy.offers.look_now_spread_pct")))
        + detect_control(evs, prices)
        + detect_capital(evs)
        + detect_listing(evs)
        + detect_orders(evs, prices, caps)
        + detect_promotional(evs)
        + detect_quiet_upgrades(evs, prices, float(cfg.get("strategy.entry.max_reaction_pct")))
    )
    uniq: dict[tuple[str, str, str], Situation] = {}
    for s_ in sits:
        uniq.setdefault((s_.isin, s_.kind, s_.date), s_)
    sits = list(uniq.values())
    for s in sits:
        c = caps.get(s.isin, {})
        s.facts["mcap_eur_m"] = c.get("mcap_eur_m")
        s.facts["liquidity_band_usd"] = c.get("band")
        s.facts["exclusion_flag"] = c.get("exclusion_category")
    sits.sort(key=lambda s: (s.priority, s.date), reverse=False)
    sits.sort(key=lambda s: s.priority)
    with open(d / args.events / "situations.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(asdict(sits[0]).keys()) if sits else ["company"])
        w.writeheader()
        for s in sits:
            row = asdict(s)
            row["facts"] = json.dumps(row["facts"], ensure_ascii=False)
            row["check"] = " | ".join(row["check"])
            w.writerow(row)
    lines = [
        "# Situations board (France)",
        "",
        f"_Generated {datetime.now(PARIS):%Y-%m-%d %H:%M} from {len(evs)} classified filings."
        " Priority A = look now, B = worth a look, C = monitor. Facts are copied from AMF"
        " filings; numbers computed in Python; prices are IBKR closes (15-min delayed)._",
        "",
    ]
    for s in sits:
        if s.priority == "C":
            continue  # monitor-only items stay in situations.csv
        facts = ", ".join(f"{k}={v}" for k, v in s.facts.items() if v not in (None, "", []))
        lines += [
            f"### [{s.priority}] {s.company} · {s.kind} · {s.date}",
            f"{s.headline}",
            f"- **Why:** {s.why}",
            f"- **Facts:** {facts}",
            f"- **Check:** {'; '.join(s.check)}",
            f"- Source: AMF filing {s.source_uid} (sha256 {s.source_sha256[:12]}…)",
            "",
        ]
    (cfg.root / "docs" / "SITUATIONS.md").write_text("\n".join(lines))
    counts = defaultdict(int)
    for s in sits:
        counts[(s.kind, s.priority)] += 1
    print(f"{len(sits)} situations:", dict(sorted(counts.items())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
