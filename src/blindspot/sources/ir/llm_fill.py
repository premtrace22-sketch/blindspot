"""LLM-assisted pass over the IR-map gaps (SPEC §3.1 "LLM-assisted IR map", D-046).

Two jobs, both cheap-model calls on the Claude subscription (background allowance):
1. No verified website: the model proposes up to three domains; each is crawled and kept
   only if the page title carries the company's name and the site has an IR page
   (same check as a name-based guess). Unverified proposals are recorded, never used.
2. Website known but the IR page, releases or reports page missing: the model reads the
   numbered list of links actually found on the home and IR pages and answers with link
   NUMBERS per category. Python maps numbers back to those links, so no URL can be invented;
   it only fills categories the rules left empty, and records which ones it filled.

Run:  scripts/run python -m blindspot.sources.ir.llm_fill [--max 120] [--workers 3]
"""

from __future__ import annotations

import argparse
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from blindspot import log
from blindspot.budget.guard import BudgetExceeded, Priority
from blindspot.config import settings
from blindspot.llm import client as llm
from blindspot.llm.backends import LLMError
from blindspot.sources.http import PoliteClient
from blindspot.sources.ir.mapper import CATEGORIES, Site, map_company, same_site

logger = log.get("ir.llm_fill")
CORE = ("ir_page", "press_releases", "reports")
DOMAIN = re.compile(r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}$")
MAX_LINKS = 180


class WebsiteProposal(BaseModel):
    domains: list[str] = Field(default_factory=list, max_length=3)


class PageChoice(BaseModel):
    ir_page: int | None = None
    press_releases: int | None = None
    reports: int | None = None
    presentations: int | None = None
    calendar: int | None = None
    webcasts: int | None = None
    analyst_coverage: int | None = None
    shareholding: int | None = None
    governance: int | None = None
    email_alerts: int | None = None


def clean_domain(d: str) -> str | None:
    d = d.strip().lower()
    d = re.sub(r"^https?://", "", d).split("/")[0]
    d = d.removeprefix("www.")
    return d if DOMAIN.match(d) else None


def link_list(site: Site, urls: list[str], domain: str) -> list[tuple[str, str]]:
    """Same-site, non-PDF links from the given pages, deduplicated, in page order."""
    seen, out = set(), []
    for u in urls:
        got = site.fetch(u)
        if not got:
            continue
        for href, text in got[1].links:
            base = href.split("#")[0]
            if (
                base in seen
                or not same_site(base, domain)
                or base.lower().split("?")[0].endswith(".pdf")
                or len(base) > 250
            ):
                continue
            seen.add(base)
            out.append((base, " ".join(text.split())[:80]))
    return out[:MAX_LINKS]


def apply_choice(m: dict, choice: PageChoice, links: list[tuple[str, str]], version: str) -> list:
    """Fill only empty categories with links from the list; returns the categories filled."""
    filled = []
    for cat, idx in choice.model_dump().items():
        if idx is None or not (1 <= idx <= len(links)):
            continue
        url = links[idx - 1][0]
        if cat == "ir_page":
            if not m.get("ir_page"):
                m["ir_page"] = url
                filled.append(cat)
        elif cat in CATEGORIES and not (m.get("pages") or {}).get(cat):
            m.setdefault("pages", {})[cat] = url
            filled.append(cat)
    if filled:
        m["llm_filled"] = {"categories": filled, "prompt": version}
    return filled


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=120, help="max LLM calls this run")
    ap.add_argument("--workers", type=int, default=3)
    args = ap.parse_args(argv)
    cfg = settings()
    log.configure(cfg.path("paths.log_dir"))
    backend = llm.make_backend(cfg)
    web_sys, web_ver = llm.load_prompt("ir_website")
    page_sys, page_ver = llm.load_prompt("ir_pages")
    lock, stop, calls = threading.Lock(), threading.Event(), {"n": 0}
    paths = sorted((cfg.root / "ir_maps").glob("*.yaml"))

    def ask(task, system, user, schema, version):
        with lock:
            if calls["n"] >= args.max:
                stop.set()
            calls["n"] += 1
        if stop.is_set():
            return None
        try:
            return llm.call_with_sessions(
                cfg.db_file,
                cfg,
                backend,
                task=task,
                priority=Priority.BACKGROUND,
                role="cheap",
                system=system,
                user=user,
                schema=schema,
                prompt_version=version,
                lock=lock,
            )
        except BudgetExceeded as e:
            logger.warning("stopped_by_cap", reason=str(e))
            stop.set()
        except LLMError as e:
            logger.warning("llm_failed", task=task, error=str(e)[:200])
        return None

    def one(path: Path) -> str:
        try:
            return fill(path)
        except Exception as e:  # noqa: BLE001 - one bad file/site must not stop the run
            logger.warning("fill_failed", file=path.name, error=repr(e)[:200])
            return "error"

    def fill(path: Path) -> str:
        m = yaml.safe_load(path.read_text()) or {}
        if not m.get("website") and any("LLM proposed" in n for n in m.get("notes") or []):
            return "already proposed"
        if stop.is_set() or (m.get("manual") or {}).get("website"):
            return "skipped"
        name, isin = m.get("company"), m.get("isin")
        status = "unchanged"
        if not m.get("website"):
            prop = ask(
                "ir_website",
                web_sys,
                f"Company: {name}\nISIN: {isin}\nListed in France.",
                WebsiteProposal,
                web_ver,
            )
            domains = [d for d in (clean_domain(x) for x in (prop.domains if prop else [])) if d]
            if not domains:
                return "no proposal"
            manual = m.get("manual") or {}
            new = map_company(cfg, isin, name, {"website": None, "hosts": [], "proposed": domains})
            new["manual"] = manual
            if not new.get("website"):
                m.setdefault("notes", []).append(
                    f"LLM proposed {', '.join(domains)}: not verified on the site ({web_ver})"
                )
                path.write_text(yaml.safe_dump(m, allow_unicode=True, sort_keys=False, width=100))
                return "proposal rejected"
            m, status = new, "website found"
        if all((m.get("pages") or {}).get(c) for c in CORE[1:]) and m.get("ir_page"):
            path.write_text(yaml.safe_dump(m, allow_unicode=True, sort_keys=False, width=100))
            return status
        site = Site(PoliteClient(cfg.user_agent), m["website"])
        start = [f"https://www.{m['website']}/"] + ([m["ir_page"]] if m.get("ir_page") else [])
        links = link_list(site, start, m["website"])
        if len(links) < 5:
            links = link_list(site, [f"https://{m['website']}/"], m["website"]) or links
        if links:
            numbered = "\n".join(
                f"{i}. {t or '(no text)'} — {u}" for i, (u, t) in enumerate(links, 1)
            )
            choice = ask(
                "ir_pages",
                page_sys,
                f"Company: {name}\nWebsite: {m['website']}\n\nLinks:\n{numbered}",
                PageChoice,
                page_ver,
            )
            if choice and apply_choice(m, choice, links, page_ver):
                status = "pages filled" if status == "unchanged" else status + " + pages filled"
        path.write_text(yaml.safe_dump(m, allow_unicode=True, sort_keys=False, width=100))
        return status

    todo = []
    for p in paths:
        m = yaml.safe_load(p.read_text()) or {}
        pages = m.get("pages") or {}
        if not m.get("website") or not m.get("ir_page") or not all(pages.get(c) for c in CORE[1:]):
            todo.append(p)
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        results = list(ex.map(one, todo))
    from collections import Counter

    print(f"{len(todo)} maps with gaps; LLM calls {min(calls['n'], args.max)}")
    print(dict(Counter(results)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
