"""Content-addressed raw document store (D-003).

Bytes are written once under data/raw/ab/cd/<sha256>.<ext>. The DB records the hash and
the first time we saw it; each URL where it appeared is a row in document_sightings.
"""

from __future__ import annotations

import hashlib
import os
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import duckdb


@dataclass(frozen=True)
class StoredDoc:
    sha256: str
    path: Path
    is_new: bool


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def path_for(raw_dir: Path, sha: str, ext: str) -> Path:
    ext = ext.lstrip(".").lower() or "bin"
    return raw_dir / sha[:2] / sha[2:4] / f"{sha}.{ext}"


def put(
    con: duckdb.DuckDBPyConnection,
    raw_dir: Path,
    data: bytes,
    ext: str,
    content_type: str | None = None,
    seen_at: datetime | None = None,
) -> StoredDoc:
    sha = sha256_bytes(data)
    target = path_for(raw_dir, sha, ext)
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".tmp-")
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp, target)  # atomic: a crash never leaves a half-written document
    seen_at = seen_at or datetime.now(UTC)
    exists = con.execute("SELECT 1 FROM documents WHERE sha256 = ?", [sha]).fetchone()
    if not exists:
        con.execute(
            "INSERT INTO documents (sha256, ext, size_bytes, content_type, first_seen) "
            "VALUES (?, ?, ?, ?, ?)",
            [sha, target.suffix.lstrip("."), len(data), content_type, seen_at],
        )
    return StoredDoc(sha256=sha, path=target, is_new=not exists)


def record_sighting(
    con: duckdb.DuckDBPyConnection,
    url: str,
    sha: str,
    source: str,
    company_id: str | None = None,
    published_at: datetime | None = None,
    observed_live: bool = True,
    seen_at: datetime | None = None,
) -> bool:
    """Upsert a (url, sha) sighting. Returns True if this URL/content pair is new."""
    seen_at = seen_at or datetime.now(UTC)
    row = con.execute(
        "SELECT 1 FROM document_sightings WHERE url = ? AND sha256 = ?", [url, sha]
    ).fetchone()
    if row:
        con.execute(
            "UPDATE document_sightings SET last_seen = ? WHERE url = ? AND sha256 = ?",
            [seen_at, url, sha],
        )
        return False
    con.execute(
        "INSERT INTO document_sightings (url, sha256, company_id, source, first_seen, "
        "published_at, last_seen, observed_live) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [url, sha, company_id, source, seen_at, published_at, seen_at, observed_live],
    )
    return True
