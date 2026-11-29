"""Classify candidate releases from the last month (D-021) with the cheap model.

The LLM only copies what the release states (numbers as text + exact quotes); Python
derives the signals. Own-share (buyback) filings need no LLM.

Run:  scripts/run python -m blindspot.phase2.events_classify
"""

from __future__ import annotations

import csv
import json
from typing import Literal

from pydantic import BaseModel, Field

from blindspot import db, log
from blindspot.budget.guard import BudgetExceeded, Priority
from blindspot.config import settings
from blindspot.llm import client as llm
from blindspot.llm.backends import LLMError

logger = log.get("phase2.classify")
LLM_TYPES = {
    "001001",
    "001002",
    "001006",
    "001007",
    "001008",
    "015000",
    "005000",
    "005001",
    "005002",
    "002003",
    "004000",
    "000000",
    "000010",
}
MAX_CHARS = 9000  # page-targeted: the first pages carry the headline figures and outlook


class Guidance(BaseModel):
    direction: Literal["raised", "confirmed", "lowered", "introduced", "none"]
    metric: str | None = Field(None, description="e.g. revenue, EBITDA margin, as written")
    period: str | None = Field(None, description="e.g. 2026, FY 2026/27, as written")
    new_target_as_written: str | None = None
    previous_target_as_written: str | None = None
    quote: str | None = None


class Sales(BaseModel):
    period: str | None = Field(None, description="period just reported, as written")
    growth_as_written: str | None = Field(None, description="stated growth, e.g. '+12,4 %'")
    organic_growth_as_written: str | None = None
    previous_period_growth_as_written: str | None = None
    quote: str | None = None


class Release(BaseModel):
    kind: Literal[
        "results",
        "sales_update",
        "guidance_update",
        "buyback_programme",
        "acquisition_disposal",
        "financing",
        "governance",
        "other",
    ]
    headline: str = Field(description="one-line English summary of what the release says")
    guidance: Guidance
    sales: Sales | None = None
    new_buyback_programme: bool = False


def main() -> int:
    cfg = settings()
    log.configure(cfg.path("paths.log_dir"))
    con = db.connect(cfg.db_file)
    d = cfg.path("paths.data_dir") / "phase2"
    system, version = llm.load_prompt("release_classify")
    backend = llm.make_backend(cfg)
    with open(d / "events.csv") as fh:
        events = list(csv.DictReader(fh))
    out_path = d / "events_classified.jsonl"
    done = set()
    if out_path.exists():  # resumable
        done = {json.loads(ln)["uid"] for ln in out_path.read_text().splitlines() if ln}
    n = 0
    with open(out_path, "a") as out:
        for e in events:
            if e["uid"] in done or e["type_code"] not in LLM_TYPES or not e["text_file"]:
                continue
            text = (d / "texts" / e["text_file"]).read_text()[:MAX_CHARS]
            if len(text.strip()) < 200:
                continue
            user = f"Company: {e['name']}\nTitle: {e['title']}\nDate: {e['published']}\n\n{text}"
            try:
                r = llm.call(
                    con,
                    cfg,
                    backend,
                    task="phase2_release_classify",
                    priority=Priority.BACKGROUND,
                    role="cheap",
                    system=system,
                    user=user,
                    schema=Release,
                    prompt_version=version,
                )
            except BudgetExceeded as exc:
                logger.warning("stopped_by_cap", reason=str(exc))
                break
            except LLMError as exc:
                logger.warning("classify_failed", uid=e["uid"], error=str(exc))
                continue
            out.write(
                json.dumps(
                    {
                        "uid": e["uid"],
                        "isin": e["isin"],
                        "name": e["name"],
                        "published": e["published"],
                        "title": e["title"],
                        "sha256": e["sha256"],
                        "prompt": version,
                        **r.model_dump(),
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
            out.flush()
            n += 1
    print(f"classified {n} releases (prompt {version})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
