"""IR map coverage report (D-045): docs/IR_MAP.md from ir_maps/*.yaml.

Counts per category, the SPEC Phase 3 target (IR sites mapped with reports and releases
detected), companies needing a manual look, webcast hosts, and the email-alert sign-up pages
(SPEC §3.6: links for the user; the system never submits forms).

Run:  scripts/run python -m blindspot.sources.ir.report
"""

from __future__ import annotations

from collections import Counter
from datetime import date
from urllib.parse import urlsplit

import yaml

from blindspot.config import settings
from blindspot.sources.ir.mapper import CATEGORIES


def main() -> int:
    cfg = settings()
    maps = [yaml.safe_load(p.read_text()) for p in sorted((cfg.root / "ir_maps").glob("*.yaml"))]
    n = len(maps)
    site = [m for m in maps if m.get("website")]
    ir = [m for m in site if m.get("ir_page")]
    pages = lambda m: m.get("pages") or {}  # noqa: E731
    core = [m for m in site if "press_releases" in pages(m) and "reports" in pages(m)]
    cat = Counter(c for m in site for c in pages(m))
    hosts = Counter(
        urlsplit(u).netloc.replace("www.", "") for m in site for u in m.get("webcast_links") or []
    )
    pct = lambda k: f"{k} ({k / n:.0%})" if n else "0"  # noqa: E731
    out = [
        f"# IR map · {date.today().isoformat()}",
        "",
        f"{n} companies (the 224-name French universe). One reviewable file per company in "
        "`ir_maps/<ISIN>.yaml`: correct a map by writing under `manual:` (e.g. "
        "`manual: {website: example.com}`); the mapper never overwrites it. Rules-based "
        "first pass; LLM page classification for the gaps is the next step.",
        "",
        "| | Companies |",
        "|---|---|",
        f"| Website verified (names the company) | {pct(len(site))} |",
        f"| Investor-relations page found | {pct(len(ir))} |",
        f"| Press releases **and** reports pages found (SPEC Phase 3 target: 90%) | "
        f"{pct(len(core))} |",
    ]
    for c in CATEGORIES:
        out.append(f"| {c.replace('_', ' ').capitalize()} page | {pct(cat.get(c, 0))} |")
    out += [
        f"| RSS feed | {pct(sum(1 for m in site if m.get('rss')))} |",
        f"| Webcast/replay links seen | {pct(sum(1 for m in site if m.get('webcast_links')))} |",
        f"| JavaScript-only site (needs a browser) | "
        f"{pct(sum(1 for m in site if m.get('needs_js')))} |",
        "",
        "## Webcast hosts seen",
        ", ".join(f"{h} ({k})" for h, k in hosts.most_common(15)) or "None.",
        "",
        "## Needs a manual look (no verified website)",
    ]
    out += [
        f"- {m['company']} ({m['isin']}): {'; '.join((m.get('notes') or ['?'])[-1:])[:160]}"
        for m in maps
        if not m.get("website")
    ] or ["- None."]
    out += [
        "",
        "## Email-alert sign-up pages (for you to subscribe a dedicated mailbox; SPEC §3.6)",
    ]
    out += [
        f"- {m['company']}: {pages(m)['email_alerts']}" for m in site if "email_alerts" in pages(m)
    ] or ["- None found."]
    (cfg.root / "docs" / "IR_MAP.md").write_text("\n".join(out) + "\n")
    print("\n".join(out[:22]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
