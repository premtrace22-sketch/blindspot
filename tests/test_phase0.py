import json
import subprocess
from datetime import UTC, datetime

import pytest
from pydantic import BaseModel

from blindspot import db
from blindspot.budget import guard
from blindspot.budget.guard import BudgetExceeded, Priority
from blindspot.jobs.runner import JobStatus, PermanentError, run
from blindspot.llm import client as llm
from blindspot.llm.backends import ClaudeCliBackend, LLMAuthError, LLMResult, Usage
from blindspot.store import raw

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)


# ---------------------------------------------------------------- config + schema
def test_config_has_spec_thresholds(cfg):
    assert cfg.get("universe.max_independent_analysts") == 3
    assert cfg.get("liquidity.max_round_trip_cost_pct") == 0.02
    assert cfg.get("engine.shorts.max_borrow_fee_annual") == 0.10
    assert cfg.get("budget.monthly_usd") == 200
    assert cfg.get("ibkr.read_only") is True


def test_migrate_is_idempotent(con):
    db.migrate(con)
    db.migrate(con)
    assert con.execute("SELECT count(*) FROM schema_version").fetchone()[0] == 1


# ---------------------------------------------------------------- raw store
def test_store_dedupes_by_hash(con, tmp_path):
    a = raw.put(con, tmp_path, b"annual report", "pdf", seen_at=NOW)
    b = raw.put(con, tmp_path, b"annual report", "pdf")
    assert a.sha256 == b.sha256 and a.is_new and not b.is_new
    assert a.path.read_bytes() == b"annual report"
    first_seen = con.execute("SELECT first_seen FROM documents").fetchone()[0]
    assert first_seen == NOW  # first_seen never moves forward


def test_sighting_upsert(con, tmp_path):
    d = raw.put(con, tmp_path, b"x", "html")
    assert raw.record_sighting(con, "https://ir.example/a", d.sha256, "ir")
    assert not raw.record_sighting(con, "https://ir.example/a", d.sha256, "ir")
    assert raw.record_sighting(con, "https://ir.example/mirror", d.sha256, "ir")


# ---------------------------------------------------------------- jobs
def test_job_done_is_skipped(con):
    calls = []
    assert run(con, "j", "e", "2026-11-28", lambda: calls.append(1)) == JobStatus.DONE
    assert run(con, "j", "e", "2026-11-28", lambda: calls.append(1)) == JobStatus.SKIPPED
    assert calls == [1]


def test_job_retries_transient_then_succeeds(con):
    attempts = {"n": 0}

    def flaky():
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise ConnectionError("blip")

    assert run(con, "j", "e", "t", flaky, backoff_seconds=0) == JobStatus.DONE
    assert con.execute("SELECT attempts FROM job_runs").fetchone()[0] == 3


def test_job_permanent_error_not_retried_and_resumable(con):
    attempts = {"n": 0}

    def bad():
        attempts["n"] += 1
        raise PermanentError("404")

    assert run(con, "j", "e", "t", bad, backoff_seconds=0) == JobStatus.FAILED
    assert attempts["n"] == 1
    # a failed key runs again next time
    assert run(con, "j", "e", "t", lambda: None) == JobStatus.DONE


# ---------------------------------------------------------------- budget guard (SPEC §7)
def _spend(con, usd):
    guard.record(con, kind="llm", cost=usd, at=NOW)


@pytest.mark.parametrize(
    "spent, priority, model, allowed, out_model",
    [
        (159, Priority.BACKGROUND, "claude-opus-5-5", True, "claude-opus-5-5"),
        (160, Priority.BACKGROUND, "claude-haiku-5-5", False, None),  # 80% pauses backfill
        (160, Priority.DAILY, "claude-opus-5-5", True, "claude-opus-5-5"),
        (200, Priority.DAILY, "claude-opus-5-5", True, "claude-haiku-5-5"),  # 100% downgrade
        (200, Priority.BACKGROUND, "claude-haiku-5-5", False, None),
    ],
)
def test_guard_thresholds(con, cfg, spent, priority, model, allowed, out_model):
    _spend(con, spent)
    d = guard.decide(con, cfg, priority, model, now=NOW)
    assert (d.allowed, d.model) == (allowed, out_model)


def test_guard_ignores_last_month(con, cfg):
    guard.record(con, kind="llm", cost=500, at=datetime(2026, 10, 31, 12, tzinfo=UTC))
    assert guard.decide(con, cfg, Priority.BACKGROUND, "claude-haiku-5-5", now=NOW).allowed


def test_cost_calc(cfg):
    c = guard.cost_usd(cfg, "claude-opus-5-5", 1_000_000, 100_000)
    assert c == pytest.approx(4.0 + 2.0)
    # Haiku above 100K prompt tokens moves to the long-context tier
    c_long = guard.cost_usd(cfg, "claude-haiku-5-5", 150_000, 0)
    assert c_long == pytest.approx(150_000 * 0.50 / 1e6)
    assert guard.cost_usd(cfg, "claude-opus-5-5", 1_000_000, 0, batch=True) == pytest.approx(2.0)
    with pytest.raises(BudgetExceeded):
        guard.cost_usd(cfg, "unknown-model", 1, 1)


def test_subscription_daily_cap(con, cfg):
    cap = cfg.get("llm.claude_cli.max_calls_per_day.background")
    for _ in range(cap):
        guard.record(con, kind="llm", cost=0, priority="background", at=NOW)
    d = guard.decide_subscription(con, cfg, Priority.BACKGROUND, "claude-haiku-5-5", now=NOW)
    assert not d.allowed


# ---------------------------------------------------------------- LLM layer
class DocClass(BaseModel):
    doc_type: str
    currency: str


def _fake_cli(stdout: dict):
    def runner(cmd, **kw):
        runner.cmd, runner.kw = cmd, kw
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(stdout), stderr="")

    return runner


def test_cli_backend_parses_structured_output(tmp_path):
    fake = _fake_cli(
        {
            "is_error": False,
            "structured_output": {"doc_type": "results", "currency": "EUR"},
            "total_cost_usd": 0.0012,
            "usage": {"input_tokens": 120, "output_tokens": 20, "cache_read_input_tokens": 0},
        }
    )
    b = ClaudeCliBackend("claude", {}, tmp_path, runner=fake)
    r = b.complete(model="claude-haiku-5-5", system="s", user="u", schema=DocClass)
    assert r.data["doc_type"] == "results" and r.cost_usd == 0 and r.notional_usd == 0.0012
    assert "--tools" in fake.cmd and fake.cmd[fake.cmd.index("--model") + 1] == "claude-haiku-5-5"
    assert "ANTHROPIC_BASE_URL" not in fake.kw["env"]  # isolated from the parent app
    assert "--strict-mcp-config" in fake.cmd  # user's MCP servers not loaded


def test_cli_backend_rejects_wrong_model(tmp_path):
    from blindspot.llm.backends import LLMError

    fake = _fake_cli(
        {
            "is_error": False,
            "structured_output": {"doc_type": "x", "currency": "y"},
            "modelUsage": {"claude-haiku-4-5-20251001": {}},
            "usage": {},
        }
    )
    b = ClaudeCliBackend("claude", {}, tmp_path, runner=fake)
    with pytest.raises(LLMError, match="instead of"):
        b.complete(model="claude-haiku-5-5", system="s", user="u", schema=DocClass)


def test_cli_backend_auth_error(tmp_path):
    fake = _fake_cli(
        {"is_error": True, "api_error_status": 401, "result": "Failed to authenticate."}
    )
    b = ClaudeCliBackend("claude", {}, tmp_path, runner=fake)
    with pytest.raises(LLMAuthError):
        b.complete(model="m", system="s", user="u", schema=DocClass)


class StubBackend:
    name = "claude_cli"

    def complete(self, **kw):
        return LLMResult(
            data={"doc_type": "results", "currency": "EUR"},
            model=kw["model"],
            usage=Usage(100, 10),
            notional_usd=0.001,
            backend=self.name,
        )


def test_call_logs_ledger_and_validates(con, cfg):
    out = llm.call(
        con,
        cfg,
        StubBackend(),
        task="classify",
        priority=Priority.DAILY,
        role="cheap",
        system="s",
        user="u",
        schema=DocClass,
        prompt_version="classify.v1",
    )
    assert out.currency == "EUR"
    row = con.execute(
        "SELECT model, cost_usd, notional_usd, backend, prompt_version FROM spend_ledger"
    ).fetchone()
    assert row == ("claude-haiku-5-5", 0.0, 0.001, "claude_cli", "classify.v1")
