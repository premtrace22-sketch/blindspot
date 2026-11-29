"""DuckDB connection + schema bootstrap (D-002: one file, one writer)."""

from __future__ import annotations

import random
import time
from collections.abc import Iterator
from contextlib import contextmanager
from importlib import resources
from pathlib import Path

import duckdb

SCHEMA_VERSION = 1


def connect(db_file: Path | str, wait_seconds: float = 120.0) -> duckdb.DuckDBPyConnection:
    """Open the DB. If another process holds the write lock, retry until wait_seconds.
    Long jobs should use `session()` per unit of work so locks stay short (D-028)."""
    if str(db_file) != ":memory:":
        Path(db_file).parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + wait_seconds
    while True:
        try:
            con = duckdb.connect(str(db_file))
            break
        except duckdb.IOException as exc:
            if "lock" not in str(exc).lower() or time.monotonic() > deadline:
                raise
            time.sleep(0.5 + random.random())
    con.execute("SET TimeZone = 'UTC'")
    migrate(con)
    return con


@contextmanager
def session(db_file: Path | str) -> Iterator[duckdb.DuckDBPyConnection]:
    """Short-lived connection: open, do one unit of work, close (releases the lock)."""
    con = connect(db_file)
    try:
        yield con
    finally:
        con.close()


def migrate(con: duckdb.DuckDBPyConnection) -> None:
    sql = resources.files(__package__).joinpath("schema.sql").read_text()
    con.execute(sql)
    con.execute(
        "INSERT INTO schema_version (version) SELECT ? WHERE NOT EXISTS "
        "(SELECT 1 FROM schema_version WHERE version = ?)",
        [SCHEMA_VERSION, SCHEMA_VERSION],
    )
