"""Analyst + Red-team briefs for priority-A situations (strong model, subscription).

The models write prose and scenario anchors; Python computes expected value and asymmetry.
Run:  scripts/run python -m blindspot.situations.brief --events backtest [--max 8]
"""

from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from blindspot import log
from blindspot.budget.guard import Priority
from blindspot.config import settings
from blindspot.llm import client as llm
from blindspot.situations import base_rates
from blindspot.situations.dossier import build as build_dossier

logger = log.get("situations.brief")
PARIS = ZoneInfo("Europe/Paris")


class Scenario(BaseModel):
    name: Literal["bull", "base", "bear"]
    description: str
    probability: float = Field(ge=0, le=1)
    target_price_eur: float | None = None
    basis: str


class Brief(BaseModel):
    thesis: str
    why_mispriced: str
    scenarios: list[Scenario]
    catalysts: list[str]
    thesis_breakers: list[str]
    what_to_verify: list[str]


class RedTeam(BaseModel):
    strongest_objection: str
    other_objections: list[str]
    probability_adjustments: list[str]
    verdict: Literal["pass_to_investor", "needs_more_work", "reject"]
    verdict_reason: str


def ev_stats(scen: list[Scenario], price: float | None) -> dict:
    """Probability-weighted target and upside/downside, computed in Python."""
    usable = [s for s in scen if s.target_price_eur]
    if not price or len(usable) < 3:
        return {}
    tot = sum(s.probability for s in usable) or 1.0
    ev = sum(s.probability * s.target_price_eur for s in usable) / tot
    up = next(s for s in usable if s.name == "bull").target_price_eur / price - 1
    down = next(s for s in usable if s.name == "bear").target_price_eur / price - 1
    return {
        "expected_price": round(ev, 2),
        "expected_return_pct": round((ev / price - 1) * 100, 1),
        "bull_pct": round(up * 100, 1),
        "bear_pct": round(down * 100, 1),
        "asymmetry": round(abs(up / down), 2) if down < 0 else None,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", default="backtest")
    ap.add_argument("--max", type=int, default=8)
    ap.add_argument("--manual", help="CSV of hand-built situations (facts + context text)")
    ap.add_argument("--priorities", default="A", help="which priorities to brief, e.g. AB")
    ap.add_argument("--kinds", default="", help="comma list of kinds to brief (default all)")
    args = ap.parse_args(argv)
    cfg = settings()
    log.configure(cfg.path("paths.log_dir"))
    d = cfg.path("paths.data_dir") / args.events
    backend = llm.make_backend(cfg)
    sys_a, ver_a = llm.load_prompt("situation_brief")
    sys_r, ver_r = llm.load_prompt("situation_redteam")  # latest version (v2: trade verdict)
    src = args.manual or (d / "situations.csv")
    with open(src) as fh:
        sits = [s for s in csv.DictReader(fh) if s["priority"] in args.priorities][: args.max]
    out_dir = cfg.root / "docs" / "briefs"
    out_dir.mkdir(parents=True, exist_ok=True)
    index = []
    for s in sits:
        facts = json.loads(s["facts"])
        text_file = d / "texts" / f"{s['source_uid']}.txt"
        doc = text_file.read_text()[:6000] if text_file.exists() else s.get("context", "")
        if s.get("isin", "").startswith("FR"):
            dossier = build_dossier(cfg, s["isin"])  # D-039 deep-dive from full filings
            if dossier:
                doc = f"{doc}\n\nDOSSIER (excerpts from the company's AMF filings):\n{dossier}"
        rates = base_rates.block(cfg, s["kind"])  # D-044 priors from our own backtests
        user = (
            f"Company: {s['company']} (ISIN {s['isin']})\nSituation type: {s['kind']}\n"
            f"Date: {s['date']}\nHeadline: {s['headline']}\nDetector reasoning: {s['why']}\n"
            f"Facts (computed in Python from the filing and IBKR prices): "
            f"{json.dumps(facts, ensure_ascii=False)}\n\n"
            + (f"{rates}\n\n" if rates else "")
            + f"Filing text (first pages):\n{doc}"
        )
        try:
            brief = llm.call_with_sessions(
                cfg.db_file,
                cfg,
                backend,
                task="situation_brief",
                priority=Priority.DAILY,
                role="strong",
                system=sys_a,
                user=user,
                schema=Brief,
                prompt_version=ver_a,
            )
            red = llm.call_with_sessions(
                cfg.db_file,
                cfg,
                backend,
                task="situation_redteam",
                priority=Priority.DAILY,
                role="strong",
                system=sys_r,
                user=user + "\n\nANALYST BRIEF:\n" + brief.model_dump_json(indent=1),
                schema=RedTeam,
                prompt_version=ver_r,
            )
        except Exception as exc:  # noqa: BLE001 - one failed brief must not stop the rest
            logger.warning("brief_failed", company=s["company"], error=str(exc))
            continue
        stats = ev_stats(brief.scenarios, facts.get("last_close"))
        name = f"{s['date']}_{s['company'].lower().replace(' ', '-')[:30]}.md"
        lines = [
            f"# {s['company']} · {s['kind']} · {s['date']}",
            "",
            f"_Analyst {ver_a} + Red team {ver_r} ({cfg.get('llm.strong_model')}), "
            f"{datetime.now(PARIS):%Y-%m-%d %H:%M}. Numbers in 'Expected value' are "
            "computed in Python from the scenario anchors. Not investment advice: "
            "a brief for your own judgment._",
            "",
            f"**Thesis.** {brief.thesis}",
            "",
            f"**Why mispriced.** {brief.why_mispriced}",
            "",
            "| Scenario | Prob. | Target € | Basis |",
            "|---|---|---|---|",
        ]
        for sc in brief.scenarios:
            lines.append(
                f"| {sc.name}: {sc.description} | {sc.probability:.0%} | "
                f"{sc.target_price_eur or '-'} | {sc.basis} |"
            )
        if stats:
            lines += ["", f"**Expected value (Python):** {stats}"]
        lines += [
            "",
            "**Catalysts:** " + "; ".join(brief.catalysts),
            "",
            "**Thesis breakers:** " + "; ".join(brief.thesis_breakers),
            "",
            "**Verify before acting:**",
        ] + [f"- {v}" for v in brief.what_to_verify]
        lines += [
            "",
            f"## Red team: {red.verdict}",
            f"**Strongest objection.** {red.strongest_objection}",
            "",
        ] + [f"- {o}" for o in red.other_objections]
        lines += [
            "",
            "**Probability adjustments:** " + "; ".join(red.probability_adjustments),
            "",
            f"_Verdict reason: {red.verdict_reason}_",
            "",
            f"Source: AMF filing {s['source_uid']} (sha256 {s['source_sha256'][:12]}…)",
        ]
        (out_dir / name).write_text("\n".join(lines))
        index.append(
            (
                s["company"],
                s["kind"],
                red.verdict,
                stats.get("expected_return_pct"),
                stats.get("asymmetry"),
                name,
            )
        )
        logger.info("brief_written", company=s["company"], verdict=red.verdict)
    # Accumulate: keep earlier rows, replace rows for files rewritten in this run.
    idx_path = out_dir / "INDEX.md"
    header = (
        "# Briefs\n\n| Company | Type | Red-team verdict | E[ret] % | Asymmetry | File |\n"
        "|---|---|---|---|---|---|\n"
    )
    old_rows = []
    if idx_path.exists():
        names = {n for *_, n in index}
        old_rows = [
            ln
            for ln in idx_path.read_text().splitlines()
            if ln.startswith("| ")
            and not ln.startswith("| Company")
            and not any(f"[{n}]" in ln for n in names)
        ]
    new_rows = [f"| {c} | {k} | {v} | {e} | {a} | [{n}]({n}) |" for c, k, v, e, a, n in index]
    idx_path.write_text(header + "\n".join(new_rows + old_rows) + "\n")
    print(f"{len(index)} briefs written to docs/briefs/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
