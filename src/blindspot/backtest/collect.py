"""Backtest data: AMF regulated filings (DILA) for the liquid French names over a window.

Keeps metadata for every filing of the universe ISINs and the first-pages text for the
types the engines read (results, guidance, offers, threshold crossings, capital operations).
Batches are deleted right after filtering (D-016). Resumable: processed batches are logged.

Run:  scripts/run python -m blindspot.backtest.collect --start 2026-09-01 --end 2026-11-28
"""

from __future__ import annotations

import argparse
import csv
import tarfile
from datetime import date
from pathlib import Path

from blindspot import db, log
from blindspot.config import settings
from blindspot.phase2.shares import pdf_text
from blindspot.sources import dila
from blindspot.sources.http import PoliteClient
from blindspot.store import raw

logger = log.get("backtest.collect")
NO_TEXT = {"006000", "016000"}  # share-count and liquidity-contract reports: metadata only
FIELDS = [
    "isin",
    "name",
    "uid",
    "published",
    "type_code",
    "title",
    "language",
    "batch",
    "sha256",
    "text_file",
]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--dir", default="backtest", help="data subdirectory for outputs")
    ap.add_argument("--universe-file", help="CSV with isin,name columns (default: universe/fr.csv)")
    args = ap.parse_args(argv)
    cfg = settings()
    log.configure(cfg.path("paths.log_dir"))
    out = cfg.path("paths.data_dir") / args.dir
    (out / "texts").mkdir(parents=True, exist_ok=True)
    uni_file = cfg.path("paths.data_dir") / "universe" / "fr.csv"  # D-037 widened universe
    if args.universe_file:
        uni_file = Path(args.universe_file)
    elif not uni_file.exists():
        uni_file = cfg.path("paths.data_dir") / "phase2" / "caps.csv"
    with open(uni_file) as fh:
        universe = {r["isin"]: r["name"] for r in csv.DictReader(fh) if r["isin"].startswith("FR")}
    done_log = out / "batches_done.txt"
    done = set(done_log.read_text().split()) if done_log.exists() else set()
    events_path = out / "events.csv"
    new_file = not events_path.exists()
    http = PoliteClient(cfg.user_agent)
    batches = dila.list_batches(http, date.fromisoformat(args.start), date.fromisoformat(args.end))
    tmp = cfg.path("paths.data_dir") / "cache" / "dila_tmp"
    with open(events_path, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        if new_file:
            w.writeheader()
        for b in batches:
            if b.name in done:
                continue
            path = dila.fetch_batch(http, b, tmp)
            try:
                with tarfile.open(path, "r:gz") as tf:
                    metas = []
                    for m in tf:
                        if m.isfile() and m.name.startswith("xml/"):
                            x = tf.extractfile(m)
                            f = dila.parse_metadata(x.read(), b.name) if x else None
                            if f and f.isin in universe:
                                metas.append(f)
                    con = db.connect(cfg.db_file) if metas else None
                    for f in metas:
                        row = {
                            "isin": f.isin,
                            "name": universe[f.isin],
                            "uid": f.uid,
                            "published": f.published,
                            "type_code": f.type_code,
                            "title": f.title,
                            "language": f.language,
                            "batch": b.name,
                            "sha256": "",
                            "text_file": "",
                        }
                        if f.type_code not in NO_TEXT and f.content_file:
                            try:
                                data = tf.extractfile("pdf/" + f.content_file).read()
                            except (KeyError, AttributeError):
                                data = None
                            if data:
                                doc = raw.put(
                                    con, cfg.raw_dir, data, f.content_file.rsplit(".", 1)[-1]
                                )
                                raw.record_sighting(
                                    con,
                                    f"dila:{b.name}/{f.content_file}",
                                    doc.sha256,
                                    "dila",
                                    company_id=f.isin,
                                    published_at=f.published,
                                    observed_live=False,
                                )
                                (out / "texts" / f"{f.uid}.txt").write_text(pdf_text(data))
                                row.update(sha256=doc.sha256, text_file=f"{f.uid}.txt")
                        w.writerow(row)
                    if con is not None:
                        con.close()
                    fh.flush()
            finally:
                path.unlink(missing_ok=True)
            with open(done_log, "a") as dl:
                dl.write(b.name + "\n")
            logger.info("batch_done", batch=b.name)
    print(f"{len(batches)} batches in window; events in {events_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
