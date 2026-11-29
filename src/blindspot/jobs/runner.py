"""Idempotent, resumable job runner (D-004).

A unit of work is keyed by (job, entity, as_of). Done keys are skipped on re-run; failed
or interrupted keys are retried. Transient errors retry with exponential backoff.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

import duckdb
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from blindspot import log

logger = log.get("jobs")


class JobStatus(StrEnum):
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    SKIPPED = "skipped"


class PermanentError(Exception):
    """Raise inside a job to fail it without retries (bad input, 404, budget refusal)."""


def _is_transient(exc: BaseException) -> bool:
    return not isinstance(exc, PermanentError)


def run(
    con: duckdb.DuckDBPyConnection,
    job: str,
    entity: str,
    as_of: str,
    fn: Callable[[], Any],
    max_attempts: int = 4,
    backoff_seconds: float = 2.0,
    force: bool = False,
) -> JobStatus:
    row = con.execute(
        "SELECT status FROM job_runs WHERE job = ? AND entity = ? AND as_of = ?",
        [job, entity, as_of],
    ).fetchone()
    if row and row[0] == JobStatus.DONE and not force:
        return JobStatus.SKIPPED

    now = datetime.now(UTC)
    con.execute(
        "INSERT INTO job_runs (job, entity, as_of, status, attempts, started_at) "
        "VALUES (?, ?, ?, 'running', 0, ?) "
        "ON CONFLICT (job, entity, as_of) DO UPDATE SET status = 'running', "
        "started_at = excluded.started_at, error = NULL",
        [job, entity, as_of, now],
    )

    def _attempt() -> Any:
        con.execute(
            "UPDATE job_runs SET attempts = attempts + 1 "
            "WHERE job = ? AND entity = ? AND as_of = ?",
            [job, entity, as_of],
        )
        return fn()

    wrapped = retry(
        retry=retry_if_exception(_is_transient),
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential(multiplier=backoff_seconds, max=60),
        reraise=True,
    )(_attempt)

    try:
        wrapped()
    except Exception as exc:  # noqa: BLE001 - recorded, never swallowed silently
        con.execute(
            "UPDATE job_runs SET status = 'failed', finished_at = ?, error = ? "
            "WHERE job = ? AND entity = ? AND as_of = ?",
            [datetime.now(UTC), f"{type(exc).__name__}: {exc}"[:2000], job, entity, as_of],
        )
        logger.error("job_failed", job=job, entity=entity, as_of=as_of, error=str(exc))
        return JobStatus.FAILED

    con.execute(
        "UPDATE job_runs SET status = 'done', finished_at = ? "
        "WHERE job = ? AND entity = ? AND as_of = ?",
        [datetime.now(UTC), job, entity, as_of],
    )
    return JobStatus.DONE
