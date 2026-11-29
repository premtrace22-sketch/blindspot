"""Spend ledger + budget guard (SPEC §7, D-005).

Rules:
  spend <  80% of budget  -> everything allowed
  spend >= 80%            -> BACKGROUND work (backfill, re-processing, tests) refused
  spend >= 100%           -> only DAILY work, and only on the cheap model

Spend for the month = ledger entries dated in the current month (config timezone)
+ fixed monthly subscriptions from config (counted in full from day 1, conservative).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from zoneinfo import ZoneInfo

import duckdb

from blindspot.config import Settings


class Priority(StrEnum):
    DAILY = "daily"  # the 08:00 run: always allowed, downgraded at 100%
    BACKGROUND = "background"  # backfill, re-processing, phase tests


class BudgetExceeded(Exception):
    pass


@dataclass(frozen=True)
class BudgetState:
    month: str
    spent_usd: float
    budget_usd: float

    @property
    def ratio(self) -> float:
        return self.spent_usd / self.budget_usd if self.budget_usd else float("inf")


@dataclass(frozen=True)
class Decision:
    allowed: bool
    model: str | None
    reason: str


def _month_bounds(now: datetime, tz: ZoneInfo) -> tuple[datetime, datetime, str]:
    local = now.astimezone(tz)
    start = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    end = (
        start.replace(year=start.year + 1, month=1)
        if start.month == 12
        else start.replace(month=start.month + 1)
    )
    return start, end, start.strftime("%Y-%m")


def state(
    con: duckdb.DuckDBPyConnection, cfg: Settings, now: datetime | None = None
) -> BudgetState:
    tz = ZoneInfo(cfg.get("timezone"))
    now = now or datetime.now(tz)
    start, end, label = _month_bounds(now, tz)
    ledger = con.execute(
        "SELECT coalesce(sum(cost_usd), 0) FROM spend_ledger "
        "WHERE occurred_at >= ? AND occurred_at < ?",
        [start, end],
    ).fetchone()[0]
    fixed = sum(float(v) for v in (cfg.get("budget.fixed_monthly_costs_usd", {}) or {}).values())
    return BudgetState(
        month=label,
        spent_usd=float(ledger) + fixed,
        budget_usd=float(cfg.get("budget.monthly_usd")),
    )


def decide(
    con: duckdb.DuckDBPyConnection,
    cfg: Settings,
    priority: Priority,
    requested_model: str,
    now: datetime | None = None,
) -> Decision:
    s = state(con, cfg, now)
    cheap = cfg.get("llm.cheap_model")
    if s.ratio >= float(cfg.get("budget.daily_only_at")):
        if priority is not Priority.DAILY:
            return Decision(False, None, f"budget {s.ratio:.0%} used: daily run only")
        if requested_model != cheap:
            return Decision(True, cheap, f"budget {s.ratio:.0%} used: downgraded to {cheap}")
        return Decision(True, cheap, f"budget {s.ratio:.0%} used: daily run on cheap model")
    if s.ratio >= float(cfg.get("budget.pause_non_urgent_at")) and priority is Priority.BACKGROUND:
        return Decision(False, None, f"budget {s.ratio:.0%} used: background work paused")
    return Decision(True, requested_model, "ok")


def cost_usd(
    cfg: Settings,
    model: str,
    input_tokens: int,
    output_tokens: int,
    cache_write_tokens: int = 0,
    cache_read_tokens: int = 0,
    batch: bool = False,
) -> float:
    prices = cfg.get(f"llm.prices.{model}", None)
    if prices is None:
        raise BudgetExceeded(f"no price configured for model {model}; refusing to call blind")
    p_in, p_out = prices["input"], prices["output"]
    p_cw, p_cr = prices["cache_write_5m"], prices["cache_read"]
    prompt_tokens = input_tokens + cache_write_tokens + cache_read_tokens
    threshold = prices.get("long_context_threshold_tokens")
    if threshold and prompt_tokens > threshold:
        # Long prompts are billed at the higher tier; scale cache prices by the same factor.
        factor = prices["long_context_input"] / p_in
        p_in, p_out = prices["long_context_input"], prices["long_context_output"]
        p_cw, p_cr = p_cw * factor, p_cr * factor
    total = (
        input_tokens * p_in
        + output_tokens * p_out
        + cache_write_tokens * p_cw
        + cache_read_tokens * p_cr
    ) / 1_000_000
    if batch:
        total *= 1 - float(cfg.get("llm.batch_discount"))
    return total


def record(
    con: duckdb.DuckDBPyConnection,
    *,
    kind: str,
    cost: float,
    task: str | None = None,
    priority: str | None = None,
    model: str | None = None,
    input_tokens: int | None = None,
    output_tokens: int | None = None,
    cache_write_tokens: int | None = None,
    cache_read_tokens: int | None = None,
    batch: bool = False,
    prompt_version: str | None = None,
    note: str | None = None,
    at: datetime | None = None,
    notional: float | None = None,
    backend: str | None = None,
) -> None:
    con.execute(
        "INSERT INTO spend_ledger (occurred_at, kind, task, priority, model, input_tokens, "
        "output_tokens, "
        "cache_write_tokens, cache_read_tokens, batch, cost_usd, notional_usd, backend, "
        "prompt_version, note) "
        "VALUES (coalesce(?, now()), ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            at,
            kind,
            task,
            priority,
            model,
            input_tokens,
            output_tokens,
            cache_write_tokens,
            cache_read_tokens,
            batch,
            cost,
            notional,
            backend,
            prompt_version,
            note,
        ],
    )


def calls_today(
    con: duckdb.DuckDBPyConnection, cfg: Settings, priority: Priority, now: datetime | None = None
) -> int:
    tz = ZoneInfo(cfg.get("timezone"))
    local = (now or datetime.now(tz)).astimezone(tz)
    start = local.replace(hour=0, minute=0, second=0, microsecond=0)
    return con.execute(
        "SELECT count(*) FROM spend_ledger "
        "WHERE kind = 'llm' AND priority = ? AND occurred_at >= ?",
        [priority.value, start],
    ).fetchone()[0]


def decide_subscription(
    con: duckdb.DuckDBPyConnection,
    cfg: Settings,
    priority: Priority,
    requested_model: str,
    now: datetime | None = None,
) -> Decision:
    """Subscription backend: no dollars at stake, so cap the number of automated calls per
    day instead, leaving headroom for the user's own Claude use."""
    cap = int(cfg.get(f"llm.claude_cli.max_calls_per_day.{priority.value}"))
    used = calls_today(con, cfg, priority, now)
    if used >= cap:
        return Decision(False, None, f"{priority.value} call cap reached ({used}/{cap} today)")
    return Decision(True, requested_model, f"ok ({used + 1}/{cap} today)")
