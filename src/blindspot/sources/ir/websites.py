"""Company websites from the company's own regulated filings (D-045).

Press releases end with "plus d'informations sur www.example.com"; the domain cited most often
in a company's AMF filings, weighted towards domains that contain part of its name, is taken
as its website. Agencies, newswires, regulators and social networks are ignored. No crawling:
this reads the filing texts already in the raw store. Companies without a convincing domain
get None + reason (the mapper may then try a name-based guess and verify it on the page).
"""

from __future__ import annotations

import csv
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

DIRS = ("backtest", "backtest_q2", "seed_new", "daily")
IGNORE = (
    "amf-france", "euronext", "actusnews", "globenewswire", "businesswire", "linkedin",
    "twitter", "x.com", "facebook", "youtube", "instagram", "info-financiere", "legifrance",
    "journal-officiel", "w3.org", "adobe", "google", "esma", "gleif", "europa.eu", "cision",
    "newswire", "prnewswire", "eqs", "labrador", "calameo", "bloomberg", "reuters",
    "boursorama", "zonebourse", "abcbourse", "sec.gov", "xbrl", "vimeo", "wikipedia",
    "bpifrance", "gouv.fr", "insee", "lesechos", "investir", "yahoo", "gmail", "outlook",
    "microsoft", "apple", "cnil", "bodacc", "infogreffe", "societe.com", "pappers", "ifrs",
    "efrag", "msci", "sustainalytics", "ecovadis", "fitch", "moodys", "spglobal", "kpmg",
    "deloitte", "pwc", "ey.com", "mazars", "forvis", "grant", "bdo", "rsm", "communications.",
    "newcap", "seitosei", "actifin", "edifice", "calyptus", "ulysse-communication",
    "image7", "brunswick", "publicis", "havas", "marketsolutions", "summitcast",
    "webcasts.com", "q4inc", "royalcast", "media-server", "choruscall", "streamstudio",
    "webcast", "zoom.us", "teams.microsoft", "amf.org", "france.org",
)  # fmt: skip
STOP = {
    "sa", "se", "sca", "saca", "sas", "group", "groupe", "gpe", "the", "and", "et", "de",
    "des", "du", "la", "le", "les", "societe", "company", "international", "holding",
    "industries", "technologies", "france", "regr", "rg", "prod", "cie", "compagnie",
}  # fmt: skip
URL = re.compile(
    r"(?<![@\w.-])(?:https?://)?((?:[a-z0-9][a-z0-9\-]{0,62}\.)+"
    r"(?:com|fr|eu|net|org|io|group|bio|tech|co|be|ch|de|lu|nl|es|it|uk|ai|health|energy|"
    r"finance|immo|paris|info|global))\b",
    re.I,
)


def name_tokens(company: str) -> list[str]:
    t = unicodedata.normalize("NFKD", company.lower()).encode("ascii", "ignore").decode()
    return [w for w in re.split(r"[^a-z0-9]+", t) if len(w) >= 3 and w not in STOP]


def registrable(host: str) -> str:
    """'invest.quadient.com' -> 'quadient.com' (good enough for .com/.fr style domains)."""
    parts = host.lower().strip(".").split(".")
    if parts and parts[0] == "www":
        parts = parts[1:]
    return ".".join(parts[-2:]) if len(parts) >= 2 else host


def score_domains(company: str, texts: list[str]) -> list[tuple[str, float, int, list[str]]]:
    """[(domain, score, mentions, hosts seen)] best first."""
    hosts: dict[str, Counter] = defaultdict(Counter)
    for t in texts:
        for m in URL.finditer(t):
            host = m.group(1).lower().strip(".")
            if any(i in host for i in IGNORE):
                continue
            hosts[registrable(host)][host] += 1
    toks = name_tokens(company)
    out = []
    for dom, c in hosts.items():
        n = sum(c.values())
        label = dom.split(".")[0].replace("-", "")
        match = any(tok in label or label in tok for tok in toks if len(label) >= 3)
        out.append((dom, n * (4.0 if match else 1.0), n, [h for h, _ in c.most_common(4)]))
    return sorted(out, key=lambda x: -x[1])


def from_filings(data_dir: Path, universe: dict[str, str]) -> dict[str, dict]:
    """isin -> {"website": domain | None, "evidence": str, "hosts": [...]}"""
    texts: dict[str, list[str]] = defaultdict(list)
    for sub in DIRS:
        f = data_dir / sub / "events.csv"
        if not f.exists():
            continue
        with open(f) as fh:
            for r in csv.DictReader(fh):
                if r["isin"] in universe and r.get("text_file") and len(texts[r["isin"]]) < 60:
                    p = data_dir / sub / "texts" / r["text_file"]
                    if p.exists():
                        texts[r["isin"]].append(p.read_text(errors="ignore"))
    out = {}
    for isin, name in universe.items():
        ranked = score_domains(name, texts.get(isin, []))
        if not ranked:
            why = "no filing text on file" if not texts.get(isin) else "no website in filings"
            out[isin] = {"website": None, "evidence": why, "hosts": []}
            continue
        dom, score, n, hosts = ranked[0]
        name_match = score >= 4 * n
        if not name_match and n < 3:
            out[isin] = {
                "website": None,
                "evidence": f"weak: {dom} cited {n}x, name not in domain",
                "hosts": hosts,
            }
            continue
        out[isin] = {
            "website": dom,
            "evidence": f"cited {n}x in {len(texts[isin])} filings"
            + ("" if name_match else " (domain does not contain the company name)"),
            "hosts": hosts,
        }
    return out
