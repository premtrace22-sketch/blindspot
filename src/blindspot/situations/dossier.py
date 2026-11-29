"""Deep-dive dossier for a company (D-039): the passages that decide a special situation,
pulled from the full text of its AMF filings in the raw store (page-targeted, SPEC §7).

Selection: offer-related filings, threshold notices, prospectus/capital documents and the
latest results release, newest first. Inside each PDF, keep windows around decisive keywords
(offer price, independent expert value range, valuation methods, stakes, intentions,
conditions, timetable). Python only; no LLM.
"""

from __future__ import annotations

import csv
import io
import re
from datetime import date, timedelta

from pypdf import PdfReader

from blindspot.config import Settings
from blindspot.store import raw

DIRS = ("backtest", "seed_new", "daily")
RELEVANT_CODES = {
    "009001",
    "009002",
    "009003",
    "009004",
    "009005",
    "009006",
    "009007",
    "002005",
    "002006",
    "002007",
    "023000",
    "300001",
    "300002",
    "300003",
    "300004",
    "300005",
    "300006",
    "300007",
}
TITLE_WORDS = (
    "offre",
    "offer",
    "note d'information",
    "note d’information",
    "note en réponse",
    "note en reponse",
    "expert",
    "attestation",
    "rachat",
    "retrait",
    "squeeze",
    "franchissement",
    "intention",
    "augmentation de capital",
    "capital increase",
    "résultats",
    "results",
    "chiffre d'affaires",
    "chiffre d’affaires",
    "acquérir",
    "acquire",
    "acquisition",
    "participation majoritaire",
    "controlling stake",
    "négociations exclusives",
    "exclusive negotiations",
    "rapprochement",
    "projet d'offre",
    "projet d’offre",
    "cession",
    "disposal",
)
INSIDE_INFO = {"001001", "001002", "001006", "001007", "001008", "015000"}
KEYWORDS = (
    r"expert ind[ée]pendant",
    r"attestation d['’][ée]quit[ée]",
    r"fairness",
    r"fourchette",
    r"prix de l['’]offre",
    r"offer price",
    r"prime",
    r"premium",
    r"retrait obligatoire",
    r"squeeze[- ]out",
    r"intention",
    r"d[ée]tient",
    r"holds",
    r"% du capital",
    r"droits de vote",
    r"actualisation des flux|DCF",
    r"multiples|comparables",
    r"conclusion",
    r"engagements? d['’]apport",
    r"calendrier|timetable",
    r"conditions? de l['’]offre|condition",
    r"objectif|guidance|perspectives",
)
WINDOW = 900
PER_DOC = 6000
TOTAL = 24000
MAX_PAGES = 120


def full_text(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((p.extract_text() or "") for p in reader.pages[:MAX_PAGES])
    except Exception:  # noqa: BLE001 - unreadable PDF: no text
        return ""


def windows(text: str) -> str:
    t = re.sub(r"[ \t]+", " ", text)
    spans = []
    for kw in KEYWORDS:
        for m in re.finditer(kw, t, flags=re.I):
            spans.append((max(0, m.start() - WINDOW // 2), min(len(t), m.end() + WINDOW // 2)))
    if not spans:
        return t[:PER_DOC]
    spans.sort()
    merged = [spans[0]]
    for a, b in spans[1:]:
        if a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    out, size = [], 0
    for a, b in merged:
        chunk = t[a:b].strip()
        if size + len(chunk) > PER_DOC:
            break
        out.append(chunk)
        size += len(chunk)
    return "\n…\n".join(out)


def build(cfg: Settings, isin: str, max_docs: int = 6) -> str:
    d = cfg.path("paths.data_dir")
    recent = (date.today() - timedelta(days=45)).isoformat()
    rows, seen = [], set()
    for sub in DIRS:
        f = d / sub / "events.csv"
        if not f.exists():
            continue
        with open(f) as fh:
            for r in csv.DictReader(fh):
                if r["isin"] != isin or not r.get("sha256") or r["sha256"] in seen:
                    continue
                title = (r.get("title") or "").lower()
                recent_inside = r["type_code"] in INSIDE_INFO and r["published"] >= recent
                if (
                    r["type_code"] in RELEVANT_CODES
                    or any(w in title for w in TITLE_WORDS)
                    or recent_inside
                ):
                    seen.add(r["sha256"])
                    rows.append(r)
    rows.sort(key=lambda r: r["published"], reverse=True)
    by_minute: dict[str, dict] = {}
    for r in rows:  # FR and EN versions share the timestamp: keep the French original
        k = r["published"][:16]
        if k not in by_minute or (r.get("language") or "").upper().startswith("FR"):
            by_minute[k] = r
    rows = sorted(by_minute.values(), key=lambda r: r["published"], reverse=True)
    parts, total = [], 0
    for r in rows[:max_docs]:
        path = raw.path_for(cfg.raw_dir, r["sha256"], "pdf")
        if not path.exists():
            continue
        excerpt = windows(full_text(path.read_bytes()))
        if not excerpt.strip():
            continue
        block = (
            f"=== {r['published'][:10]} · {r['title'][:140]} · AMF uid {r['uid']} "
            f"(sha256 {r['sha256'][:12]}) ===\n{excerpt}"
        )
        if total + len(block) > TOTAL:
            break
        parts.append(block)
        total += len(block)
    return "\n\n".join(parts)
