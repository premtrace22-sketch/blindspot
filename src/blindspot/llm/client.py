"""The only door to an LLM (D-005). Checks the budget/usage guard first, validates the
output against a pydantic schema, and writes one ledger row per call."""

from __future__ import annotations

from pathlib import Path

import duckdb
from pydantic import BaseModel, ValidationError

from blindspot import log
from blindspot.budget import guard
from blindspot.budget.guard import BudgetExceeded, Priority
from blindspot.config import Settings
from blindspot.llm.backends import (
    AnthropicApiBackend,
    Backend,
    ClaudeCliBackend,
    LLMError,
)

logger = log.get("llm")
PROMPTS_DIR = Path(__file__).resolve().parents[3] / "prompts"


def make_backend(cfg: Settings) -> Backend:
    kind = cfg.get("llm.backend")
    if kind == "claude_cli":
        return ClaudeCliBackend(
            executable=cfg.get("llm.claude_cli.executable"),
            model_alias=cfg.get("llm.claude_cli.model_alias"),
            workdir=cfg.path("paths.data_dir") / "llm_workdir",
            timeout_seconds=int(cfg.get("llm.claude_cli.timeout_seconds")),
        )
    if kind == "anthropic_api":
        return AnthropicApiBackend()
    raise ValueError(f"unknown llm.backend {kind!r}")


def load_prompt(name: str) -> tuple[str, str]:
    """Prompts are versioned files: prompts/<name>.v<N>.md. Returns (text, version)."""
    candidates = sorted(
        PROMPTS_DIR.glob(f"{name}.v*.md"), key=lambda p: int(p.stem.rsplit(".v", 1)[1])
    )
    if not candidates:
        raise FileNotFoundError(f"no prompt file for {name} in {PROMPTS_DIR}")
    latest = candidates[-1]
    return latest.read_text(), latest.stem


def call[T: BaseModel](
    con: duckdb.DuckDBPyConnection,
    cfg: Settings,
    backend: Backend,
    *,
    task: str,
    priority: Priority,
    role: str,  # "cheap" | "strong"
    system: str,
    user: str,
    schema: type[T],
    prompt_version: str,
    max_tokens: int = 16000,
) -> T:
    requested = cfg.get(f"llm.{role}_model")
    if backend.name == "claude_cli":
        decision = guard.decide_subscription(con, cfg, priority, requested)
    else:
        decision = guard.decide(con, cfg, priority, requested)
    if not decision.allowed:
        raise BudgetExceeded(decision.reason)

    result = backend.complete(
        model=decision.model, system=system, user=user, schema=schema, max_tokens=max_tokens
    )
    cost = result.cost_usd
    notional = result.notional_usd
    if backend.name == "anthropic_api":
        u = result.usage
        cost = guard.cost_usd(
            cfg,
            decision.model,
            u.input_tokens,
            u.output_tokens,
            u.cache_write_tokens,
            u.cache_read_tokens,
        )
        notional = cost
    guard.record(
        con,
        kind="llm",
        cost=cost,
        notional=notional,
        backend=backend.name,
        task=task,
        priority=priority.value,
        model=decision.model,
        input_tokens=result.usage.input_tokens,
        output_tokens=result.usage.output_tokens,
        cache_write_tokens=result.usage.cache_write_tokens,
        cache_read_tokens=result.usage.cache_read_tokens,
        prompt_version=prompt_version,
        note=None if decision.reason == "ok" else decision.reason,
    )
    try:
        return schema.model_validate(result.data)
    except ValidationError as exc:
        raise LLMError(f"{task}: output failed schema validation: {exc}") from exc


def call_with_sessions(
    db_file,
    cfg: Settings,
    backend: Backend,
    *,
    task: str,
    priority: Priority,
    role: str,
    system: str,
    user: str,
    schema: type[BaseModel],
    prompt_version: str,
    max_tokens: int = 16000,
    lock=None,
):
    """Like call(), but holds the DB only for the budget check and the ledger write, never
    during the model call (D-028), so other jobs can write in between. `lock` serialises DB
    access between threads of the same process."""
    import contextlib

    from blindspot import db

    guard_lock = lock or contextlib.nullcontext()
    requested = cfg.get(f"llm.{role}_model")
    with guard_lock, db.session(db_file) as con:
        decision = (
            guard.decide_subscription(con, cfg, priority, requested)
            if backend.name == "claude_cli"
            else guard.decide(con, cfg, priority, requested)
        )
    if not decision.allowed:
        raise BudgetExceeded(decision.reason)
    result = backend.complete(
        model=decision.model, system=system, user=user, schema=schema, max_tokens=max_tokens
    )
    cost, notional = result.cost_usd, result.notional_usd
    if backend.name == "anthropic_api":
        u = result.usage
        cost = guard.cost_usd(
            cfg,
            decision.model,
            u.input_tokens,
            u.output_tokens,
            u.cache_write_tokens,
            u.cache_read_tokens,
        )
        notional = cost
    with guard_lock, db.session(db_file) as con:
        guard.record(
            con,
            kind="llm",
            cost=cost,
            notional=notional,
            backend=backend.name,
            task=task,
            priority=priority.value,
            model=decision.model,
            input_tokens=result.usage.input_tokens,
            output_tokens=result.usage.output_tokens,
            cache_write_tokens=result.usage.cache_write_tokens,
            cache_read_tokens=result.usage.cache_read_tokens,
            prompt_version=prompt_version,
            note=None if decision.reason.startswith("ok") else decision.reason,
        )
    try:
        return schema.model_validate(result.data)
    except ValidationError as exc:
        raise LLMError(f"{task}: output failed schema validation: {exc}") from exc
