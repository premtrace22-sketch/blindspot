"""Parse numbers copied 'as written' by the LLM (French or English formats). Python only."""

from __future__ import annotations

import re

_NUM = r"\d{1,3}(?:[ \u00a0\u202f.]\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?"


def to_float(token: str) -> float | None:
    t = token.replace(" ", " ").replace(" ", " ").strip()
    if not t:
        return None
    if "," in t and "." in t:  # "1.234,5" (FR) or "1,234.5" (EN)
        t = (
            t.replace(".", "").replace(",", ".")
            if t.rfind(",") > t.rfind(".")
            else t.replace(",", "")
        )
    elif "," in t:
        parts = t.split(",")
        t = (
            t.replace(",", "")
            if len(parts[-1]) == 3
            and len(parts) > 1
            and all(len(p) == 3 for p in parts[1:])
            and " " not in t
            else t.replace(",", ".")
        )
    t = t.replace(" ", "")
    if t.count(".") > 1:  # "1.234.567"
        t = t.replace(".", "")
    try:
        return float(t)
    except ValueError:
        return None


def euros(text: str | None) -> float | None:
    """First amount in a text like '12,50 €', 'EUR 12.5', '12,50 euros par action'."""
    if not text:
        return None
    m = re.search(rf"({_NUM})\s*(?:€|eur|euros?)\b|(?:€|eur)\s*({_NUM})", text, flags=re.I)
    if not m:
        m = re.search(rf"({_NUM})", text)
        return to_float(m.group(1)) if m else None
    return to_float(m.group(1) or m.group(2))


def percent(text: str | None) -> float | None:
    if not text:
        return None
    m = re.search(rf"([+\-−–]?)\s*({_NUM})\s*%", text)
    if not m:
        return None
    v = to_float(m.group(2))
    if v is None:
        return None
    return -v if m.group(1) in ("-", "−", "–") else v


def euro_range(text: str | None) -> tuple[float, float] | None:
    """'entre 14,0 € et 16,5 €' / '14.0-16.5 EUR' -> (14.0, 16.5)."""
    if not text:
        return None
    nums = [to_float(x) for x in re.findall(_NUM, text)]
    nums = [x for x in nums if x is not None]
    if len(nums) >= 2:
        return (min(nums[:2]), max(nums[:2]))
    if len(nums) == 1:
        return (nums[0], nums[0])
    return None


_UNITS = [  # (regex, multiplier) — order matters: longest first
    (r"milliards?|mds?\s*€?|md€|bn|billions?", 1e9),
    (r"millions?|mio|m€|m\s*€|meur|mn|\bm\b", 1e6),
    (r"milliers?|k€|keur|\bk\b", 1e3),
]


def amount_eur(text: str | None) -> float | None:
    """'au moins 50 millions d'euros' -> 50e6; '€1.2bn' -> 1.2e9; '300 M€' -> 3e8.
    Returns None when no unit is written (a bare number is not an amount)."""
    if not text:
        return None
    low = text.lower()
    for pat, mult in _UNITS:
        m = re.search(rf"({_NUM})\s*(?:{pat})", low)
        if m:
            v = to_float(m.group(1))
            return v * mult if v is not None else None
    return None


def load_events(path) -> list[dict]:
    """Classified events, keeping the latest record per filing uid (re-reads with a newer
    prompt append a new record) and one record per FR/EN pair (same issuer and minute)."""
    import json

    by_uid: dict[str, dict] = {}
    for line in path.read_text().splitlines():
        if line:
            rec = json.loads(line)
            # v3 runs could not pick 'contract_or_order' (schema bug, D-032) but did extract
            # the order fields: normalise in Python instead of re-reading the filing.
            order = rec.get("order") or {}
            if rec.get("event_type") == "other" and order.get("amount_as_written"):
                rec["event_type"] = "contract_or_order"
            by_uid[rec["uid"]] = rec
    seen, out = set(), []
    for rec in sorted(by_uid.values(), key=lambda r: (r["event_type"] == "other", r["published"])):
        key = (rec["isin"], rec["published"][:16])
        if key not in seen:
            seen.add(key)
            out.append(rec)
    return sorted(out, key=lambda r: r["published"])


def amount_with_currency(text: str | None) -> tuple[float | None, str]:
    """Amount (in units, see amount_eur) and the currency written next to it."""
    v = amount_eur(text)
    low = (text or "").lower()
    if "$" in low or "usd" in low or "dollar" in low:
        return v, "USD"
    if "£" in low or "gbp" in low or "sterling" in low:
        return v, "GBP"
    if "chf" in low or "franc" in low:
        return v, "CHF"
    return v, "EUR"
