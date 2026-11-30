"""Classify backtest filings with the engine taxonomy (prompt event_classify.v2). Resumable.

The LLM copies facts as written; Python does every calculation downstream.
Run:  scripts/run python -m blindspot.backtest.classify
"""

from __future__ import annotations

import csv
import json
from typing import Literal

from pydantic import BaseModel

from blindspot import log
from blindspot.budget.guard import BudgetExceeded, Priority
from blindspot.config import settings
from blindspot.llm import client as llm
from blindspot.llm.backends import LLMError

logger = log.get("backtest.classify")
SKIP_TYPES = {"013001", "013002", "013003", "013004", "013005", "013006", "013007"}
# "Availability of document" notices (AGM papers, annual/half-year reports, URD, parity
# forms): 61 of 73 were "other" in Q3 and the rest repeated an earlier release (D-042).
SKIP_TYPES |= {"002001", "002002", "002003", "002009", "008000"}
MAX_CHARS = 9000
YN = Literal["yes", "no", "not_stated"]


class Threshold(BaseModel):
    holder: str | None = None
    holder_type: (
        Literal[
            "family_or_founder",
            "private_equity",
            "industrial_or_strategic",
            "activist_or_hedge_fund",
            "asset_manager",
            "company_or_employees",
            "other",
        ]
        | None
    ) = None
    direction: Literal["up", "down"] | None = None
    new_stake_as_written: str | None = None
    intends_control: YN = "not_stated"
    intends_more_buying: YN = "not_stated"
    intends_board_seats: YN = "not_stated"


class Offer(BaseModel):
    offeror: str | None = None
    kind_as_written: str | None = None
    price_as_written: str | None = None
    premium_as_written: str | None = None
    expert_value_as_written: str | None = None
    squeeze_out_intended: YN = "not_stated"


class Capital(BaseModel):
    kind_as_written: str | None = None
    discount_as_written: str | None = None
    amount_as_written: str | None = None


class Order(BaseModel):
    customer: str | None = None
    amount_as_written: str | None = None
    duration_as_written: str | None = None
    firmness_as_written: str | None = None


class Event(BaseModel):
    event_type: Literal[
        "guidance_raised",
        "guidance_lowered",
        "guidance_confirmed",
        "guidance_introduced",
        "sales_or_results",
        "threshold_crossing",
        "takeover_offer",
        "capital_increase",
        "refinancing_restructuring",
        "disposal_acquisition",
        "contract_or_order",
        "product_or_regulatory_milestone",
        "buyback",
        "listing_change",
        "management_change",
        "other",
    ]
    headline: str
    threshold: Threshold | None = None
    offer: Offer | None = None
    capital: Capital | None = None
    order: Order | None = None
    headline_has_key_fact: bool = True
    quote: str | None = None


def main(argv: list[str] | None = None) -> int:
    import argparse
    import threading
    from concurrent.futures import ThreadPoolExecutor

    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="backtest", help="data subdirectory with events.csv")
    ap.add_argument(
        "--priority",
        default="background",
        choices=["background", "daily"],
        help="which daily call allowance to use (budget guard)",
    )
    args = ap.parse_args(argv)
    cfg = settings()
    log.configure(cfg.path("paths.log_dir"))
    d = cfg.path("paths.data_dir") / args.dir
    system, version = llm.load_prompt("event_classify")
    backend = llm.make_backend(cfg)
    with open(d / "events.csv") as fh:
        events = list(csv.DictReader(fh))
    out_path = d / "events_classified.jsonl"
    done: set[str] = set()
    seen: set[tuple[str, str]] = set()  # (isin, minute): FR and EN versions of one release
    if out_path.exists():
        for x in out_path.read_text().splitlines():
            if not x:
                continue
            rec = json.loads(x)
            # 'other' from an older prompt is re-read with the current one (new types, D-032)
            if not (rec.get("event_type") == "other" and rec.get("prompt") != version):
                done.add(rec["uid"])
                seen.add((rec["isin"], rec["published"][:16]))
    todo = []
    for e in events:
        key = (e["isin"], e["published"][:16])  # FR and EN versions share the timestamp
        if (
            e["uid"] in done or e["type_code"] in SKIP_TYPES or not e["text_file"] or key in seen
        ):  # skip FR/EN duplicates of the same release
            continue
        seen.add(key)
        text = (d / "texts" / e["text_file"]).read_text()[:MAX_CHARS]
        if len(text.strip()) >= 150:
            todo.append((e, text))
    db_lock, out_lock, stop = threading.Lock(), threading.Lock(), threading.Event()
    counter = {"n": 0}

    def work(item) -> None:
        e, text = item
        if stop.is_set():
            return
        user = f"Company: {e['name']}\nTitle: {e['title']}\nDate: {e['published']}\n\n{text}"
        try:
            r = llm.call_with_sessions(
                cfg.db_file,
                cfg,
                backend,
                task="backtest_event_classify",
                priority=Priority(args.priority),
                role="cheap",
                system=system,
                user=user,
                schema=Event,
                prompt_version=version,
                lock=db_lock,
            )
        except BudgetExceeded as exc:
            logger.warning("stopped_by_cap", reason=str(exc))
            stop.set()
            return
        except LLMError as exc:
            logger.warning("classify_failed", uid=e["uid"], error=str(exc))
            return
        rec = {
            "uid": e["uid"],
            "isin": e["isin"],
            "name": e["name"],
            "published": e["published"],
            "type_code": e["type_code"],
            "title": e["title"],
            "sha256": e["sha256"],
            "prompt": version,
            **r.model_dump(),
        }
        with out_lock, open(out_path, "a") as out:
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            counter["n"] += 1

    workers = int(cfg.get("llm.claude_cli.parallel_calls", 3))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(work, todo))
    print(f"classified {counter['n']} filings of {len(todo)} pending (prompt {version})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
