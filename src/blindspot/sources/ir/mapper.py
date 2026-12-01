"""IR map per company (SPEC §3.1, D-045): where its releases, reports, presentations,
financial calendar, webcasts, analyst-coverage page, shareholding, governance, RSS and email
alerts live. One reviewable YAML per company in ir_maps/ (edit it by hand to correct a map:
fields under `manual:` are never overwritten).

Crawl rules: robots.txt honoured, >= 3 s between requests to a domain, no logins, no forms,
at most ~8 pages per site. Rules (keywords in link text/URL) classify links; the LLM fallback
for unclear pages is a later step. Sites that render with JavaScript only are flagged.

Run:  scripts/run python -m blindspot.sources.ir.mapper [--isin FR...] [--workers 8]
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx
import yaml

from blindspot import log
from blindspot.config import settings
from blindspot.sources.http import PoliteClient, RobotsDisallowed
from blindspot.sources.ir.websites import from_filings, name_tokens, registrable

logger = log.get("ir.mapper")

IR_WORDS = (
    "investisseur", "investor", "actionnaire", "shareholder", "finance", "bourse",
    "relations-investisseurs", "informations-financieres", "financial-information",
    "information-financiere", "informations financières", "espace actionnaires",
)  # fmt: skip
CATEGORIES = {
    "press_releases": (
        "communique", "communiques de presse", "press release", "news", "actualite",
        "actualites", "newsroom",
    ),
    "reports": (
        "rapport", "rapports financiers", "report", "document d'enregistrement universel",
        "universal registration document", "urd", "publication", "documentation",
        "information reglementee", "regulated information", "informations financieres",
        "financial information",
    ),
    "presentations": ("presentation", "slides", "investor day", "capital markets day"),
    "calendar": ("agenda", "calendrier", "calendar", "financial calendar", "evenement", "event"),
    "webcasts": ("webcast", "replay", "conference telephonique", "conference call", "audio"),
    "analyst_coverage": ("analyste", "analyst", "couverture", "coverage", "consensus"),
    "shareholding": (
        "actionnariat", "shareholding", "shareholder structure", "repartition du capital",
        "structure du capital", "capital social", "share capital",
    ),
    "governance": ("gouvernance", "governance", "assemblee generale", "general meeting", "agm"),
    "email_alerts": (
        "alerte", "alert", "newsletter", "abonnement", "abonner", "subscribe", "inscription",
        "mailing list",
    ),
}  # fmt: skip
WEBCAST_HOSTS = (
    "media-server.com", "royalcast.com", "webcasts.com", "q4inc.com", "choruscall",
    "streamstudio", "webcast", "youtube.com", "youtu.be", "vimeo.com", "summitcast",
    "livestorm", "zoom.us", "brightcove", "kaltura", "wistia", "lumiconnect", "openexchange",
)  # fmt: skip
PLATFORM_HOSTS = (
    "actusnews", "euroland", "investis", "q4cdn", "q4inc", "labrador", "eqs", "wcm",
    "cision", "globenewswire", "businesswire", "tradingview", "infront", "boursorama",
    "edgar-online", "marketscreener", "finance-net", "lumibird",
)  # fmt: skip
MAX_PAGES = 10


class Links(HTMLParser):
    """Collects <a href> with text, RSS <link>s, iframe/script sources and the <title>."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self.rss: list[str] = []
        self.srcs: list[str] = []
        self.title = ""
        self._a: list[str] | None = None
        self._href = ""
        self._in_title = False
        self.text_len = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and a.get("href"):
            self._a, self._href = [a.get("title") or a.get("aria-label") or ""], a["href"]
        elif tag == "link" and "rss" in (a.get("type") or "") + (a.get("href") or ""):
            self.rss.append(a.get("href") or "")
        elif tag in ("iframe", "script", "embed", "source") and a.get("src"):
            self.srcs.append(a["src"])
        elif tag == "title":
            self._in_title = True

    def handle_endtag(self, tag):
        if tag == "a" and self._a is not None:
            self.links.append((self._href, " ".join(" ".join(self._a).split())))
            self._a = None
        elif tag == "title":
            self._in_title = False

    def handle_data(self, data):
        self.text_len += len(data.strip())
        if self._a is not None:
            self._a.append(data)
        if self._in_title:
            self.title += data


def fold(s: str) -> str:
    return unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()


def parse(html: str, base: str) -> Links:
    p = Links()
    with contextlib.suppress(Exception):  # malformed HTML: keep what was parsed
        p.feed(html)
    p.links = [(urljoin(base, h), t) for h, t in p.links if not h.startswith(("mailto:", "tel:"))]
    p.rss = [urljoin(base, h) for h in p.rss]
    p.srcs = [urljoin(base, h) for h in p.srcs]
    return p


def same_site(url: str, domain: str) -> bool:
    return registrable(urlsplit(url).netloc) == registrable(domain)


def has_word(w: str, s: str) -> bool:
    """Whole-word match on folded text ("finance" does not match "financement")."""
    pat = r"(?<![a-z0-9])" + re.escape(fold(w)) + r"s?(?![a-z])"  # plural allowed
    return re.search(pat, s) is not None


def link_score(url: str, text: str, words: tuple[str, ...], prefix: str = "") -> int:
    parts = urlsplit(url)
    u = re.sub(r"[-_/.?=&]+", " ", fold(parts.netloc + " " + parts.path))
    t = fold(text)
    score = sum(2 for w in words if has_word(w, t)) + sum(1 for w in words if has_word(w, u))
    if score and prefix and url.startswith(prefix):
        score += 2  # inside the IR section
    return score


class Site:
    def __init__(self, http: PoliteClient, domain: str):
        self.http, self.domain, self.pages = http, domain, 0
        self.errors: list[str] = []

    def fetch(self, url: str) -> tuple[str, Links] | None:
        if self.pages >= MAX_PAGES:
            return None
        self.pages += 1
        try:
            r = self.http.get(url)
        except RobotsDisallowed:
            self.errors.append(f"robots.txt disallows {url}")
            return None
        except (httpx.HTTPError, ValueError) as e:
            self.errors.append(f"{url}: {type(e).__name__} {str(e)[:80]}")
            return None
        if "html" not in r.headers.get("content-type", "html"):
            return None
        return str(r.url), parse(r.text, str(r.url))


def names_company(page: Links, company: str) -> bool:
    toks = name_tokens(company)
    hay = fold(page.title) + " " + " ".join(fold(t) + " " + fold(u) for u, t in page.links[:400])
    return any(t in hay for t in toks)


def names_company_strictly(page: Links, company: str) -> bool:
    """For guessed domains: the page title carries the company's first two name tokens."""
    toks = name_tokens(company)[:2]
    title = re.sub(r"[^a-z0-9]+", "", fold(page.title))
    return bool(toks) and all(t in title for t in toks)


def guesses(company: str) -> list[str]:
    toks = name_tokens(company)
    if not toks:
        return []
    first, joined, hyph = toks[0], "".join(toks[:2]), "-".join(toks[:2])
    out = [
        f"{first}.com",
        f"{first}.fr",
        f"{joined}.com",
        f"{hyph}.com",
        f"{hyph}.fr",
        f"groupe-{first}.com",
        f"{first}-group.com",
    ]
    return list(dict.fromkeys(out))


IR_PATHS = ("/investisseurs/", "/investors/", "/finance/", "/en/investors/")
IR_HOST = re.compile(r"(ir|invest|investors?|investisseurs?|finance|bourse|actionnaires?)\.")


def find_ir(site: Site, home_url: str, page: Links, hosts: list[str]) -> str | None:
    """IR landing page: the site itself if it is a finance site, an IR host cited in the
    filings, the best IR link on the home page, else the usual IR paths (fetched, so they
    count against the page budget)."""
    if re.search(r"finance|invest|bourse", site.domain.split(".")[0]):
        return home_url
    ir_hosts = [h for h in hosts if IR_HOST.match(h)]
    if ir_hosts:
        return f"https://{ir_hosts[0]}/"
    best, best_score = None, 0
    for u, t in page.links:
        if not same_site(u, site.domain):
            continue
        text_score = sum(2 for w in IR_WORDS if has_word(w, fold(t)))
        score = link_score(u, t, IR_WORDS)
        if (text_score >= 2 or score >= 3) and score > best_score:
            best, best_score = u, score
    if best:
        return best
    root = f"{urlsplit(home_url).scheme}://{urlsplit(home_url).netloc}"
    for path in IR_PATHS:
        got = site.fetch(root + path)
        if got and (
            any(has_word(w, fold(got[1].title)) for w in IR_WORDS)
            or sum(link_score(u, t, IR_WORDS) for u, t in got[1].links) >= 6
        ):
            return got[0]
    return None


def map_company(cfg, isin: str, company: str, hint: dict) -> dict:
    http = PoliteClient(cfg.user_agent)
    m: dict = {
        "company": company,
        "isin": isin,
        "checked_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "website": None,
        "website_evidence": hint.get("evidence"),
        "ir_page": None,
        "pages": {},
        "rss": [],
        "webcast_links": [],
        "platforms": [],
        "pdf_links_seen": 0,
        "needs_js": False,
        "notes": [],
    }
    proposed = list(hint.get("proposed") or [])  # LLM proposals: checked like guesses (D-046)
    candidates = [hint["website"]] if hint.get("website") else []
    candidates += [d for d in proposed if d not in candidates]
    if not proposed:
        candidates += [g for g in guesses(company) if g not in candidates]
    home = None
    for dom in candidates[:6]:
        site = Site(http, dom)
        got = site.fetch(f"https://www.{dom}/") or site.fetch(f"https://{dom}/")
        guessed = dom != hint.get("website") or bool(proposed)
        strong = not guessed and "does not contain" not in (hint.get("evidence") or "")
        if got and strong and not names_company(got[1], company):
            # cited often in its own filings and the domain carries its name: keep it
            m["notes"].append(f"{dom}: home page did not show the name (cookie wall or script)")
            home, m["website"] = (site, got), dom
            break
        if got and (
            names_company_strictly(got[1], company) if guessed else names_company(got[1], company)
        ):
            home, m["website"] = (site, got), dom
            if guessed:
                m["website_evidence"] = (
                    "proposed by the LLM; guess verified: company name in the page title"
                    if dom in proposed
                    else "name-based guess: company name in the page title"
                )
            break
        if got and dom == hint.get("website"):
            m["notes"].append(f"{dom} (from filings) does not name the company on its home page")
        m["notes"] += site.errors[:2]
    if home is None:
        m["notes"].append("no verified website: review by hand")
        return m
    site, (home_url, page) = home
    if len(page.links) < 15 and page.text_len < 500:
        m["needs_js"] = True
    ir_url = find_ir(site, home_url, page, hint.get("hosts", []))
    weak_site = "does not contain" in (m["website_evidence"] or "") or "guess" in (
        m["website_evidence"] or ""
    )
    if weak_site and not ir_url:
        m["website"] = None
        m["notes"].append(
            f"{site.domain} (weak evidence: name not in domain, or a guess) has no "
            "investor-relations page: probably not the corporate site; review by hand"
        )
        return m
    pages_seen = [page]
    if ir_url:
        got = (home_url, page) if ir_url == home_url else site.fetch(ir_url)
        if got:
            m["ir_page"] = got[0]
            if got[1] is not page:
                pages_seen.append(got[1])
    else:
        m["notes"].append("no investor-relations link found on the home page")
    # categorise links on the IR page (and home page), then open the top pages to see documents
    ir_prefix = m["ir_page"].rsplit("/", 1)[0] if m["ir_page"] else ""
    all_links = [  # same-site links (IR section scored higher); skip tracker/redirect URLs
        (u, t) for p in pages_seen for u, t in p.links if len(u) < 300 and "checkpoint" not in u
    ]
    for cat, words in CATEGORIES.items():
        best = sorted(
            (
                (link_score(u, t, words, ir_prefix), u)
                for u, t in all_links
                if not u.lower().split("?")[0].endswith(".pdf")
            ),
            reverse=True,
        )
        if best and best[0][0] >= 2:
            m["pages"][cat] = best[0][1]
    for cat in ("press_releases", "reports", "presentations", "webcasts", "calendar"):
        url = m["pages"].get(cat)
        if url and same_site(url, site.domain):
            got = site.fetch(url)
            if got:
                pages_seen.append(got[1])
    all_links = [(u, t) for p in pages_seen for u, t in p.links]
    srcs = [s for p in pages_seen for s in p.srcs]
    m["pdf_links_seen"] = len({u for u, _ in all_links if u.lower().split("?")[0].endswith(".pdf")})
    m["webcast_links"] = sorted(
        {u for u, _ in all_links if any(h in u.lower() for h in WEBCAST_HOSTS)}
        | {s for s in srcs if any(h in s.lower() for h in WEBCAST_HOSTS)}
    )[:10]
    m["platforms"] = sorted(
        {h for h in PLATFORM_HOSTS for u in [*(u for u, _ in all_links), *srcs] if h in u.lower()}
    )
    m["rss"] = sorted({r for p in pages_seen for r in p.rss})[:5]
    m["notes"] += site.errors[:3]
    m["requests"] = http.requests_made
    return m


def load_manual(path: Path) -> dict:
    if path.exists():
        old = yaml.safe_load(path.read_text()) or {}
        return old.get("manual") or {}
    return {}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--isin", action="append", help="map only these ISINs")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--only-gaps", action="store_true", help="redo maps without an IR page")
    args = ap.parse_args(argv)
    cfg = settings()
    log.configure(cfg.path("paths.log_dir"))
    data = cfg.path("paths.data_dir")
    with open(data / "universe" / "fr.csv") as fh:
        uni = {r["isin"]: r["name"] for r in csv.DictReader(fh)}
    if args.isin:
        uni = {k: v for k, v in uni.items() if k in args.isin}
    if args.only_gaps:
        done = set()
        for f in (cfg.root / "ir_maps").glob("*.yaml"):
            old = yaml.safe_load(f.read_text()) or {}
            if old.get("ir_page"):
                done.add(f.stem)
        uni = {k: v for k, v in uni.items() if k not in done}
    hints = from_filings(data, uni)
    out_dir = cfg.root / "ir_maps"
    out_dir.mkdir(exist_ok=True)

    def one(item):
        isin, name = item
        path = out_dir / f"{isin}.yaml"
        manual = load_manual(path)
        hint = dict(hints[isin])
        if manual.get("website"):
            hint.update(website=manual["website"], evidence="set by hand")
        try:
            m = map_company(cfg, isin, name, hint)
        except Exception as e:  # noqa: BLE001 - one bad site must not stop the run
            m = {"company": name, "isin": isin, "notes": [f"mapper error: {e!r}"[:200]]}
        m["manual"] = manual or {}
        path.write_text(yaml.safe_dump(m, allow_unicode=True, sort_keys=False, width=100))
        logger.info("ir_mapped", isin=isin, website=m.get("website"), ir=m.get("ir_page"))
        return m

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        maps = list(ex.map(one, sorted(uni.items(), key=lambda kv: kv[1])))
    print(f"mapped {len(maps)} companies into {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
