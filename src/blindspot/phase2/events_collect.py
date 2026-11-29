"""Collect the last month of regulated filings for the Phase 2 candidates (D-021).

For each DILA batch in the window: keep metadata for candidate ISINs; for release types
that can carry guidance, sales or buyback news, store the PDF in the raw store and save
the text of its first pages for classification. Whole-market batches are deleted at once.

Run:  scripts/run python -m blindspot.phase2.events_collect --days 31
"""

from __future__ import annotations

import argparse
import csv
import tarfile
from datetime import date, timedelta

from blindspot import db, log
from blindspot.config import settings
from blindspot.phase2.shares import pdf_text
from blindspot.sources import dila
from blindspot.sources.http import PoliteClient
from blindspot.store import raw

logger = log.get("phase2.events")

RELEVANT = {
    "001001",
    "001002",
    "001006",
    "001007",
    "001008",
    "015000",  # inside information
    "005000",
    "005001",
    "005002",  # quarterly information
    "002003",
    "004000",  # half-year report
    "002002",
    "003000",  # annual report
    "000000",
    "000010",  # releases (news bank)
    "013001",
    "013002",
    "013003",
    "013004",
    "013005",
    "013006",
    "013007",  # own shares
}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=31)
    args = ap.parse_args(argv)
    cfg = settings()
    log.configure(cfg.path("paths.log_dir"))
    con = db.connect(cfg.db_file)
    d = cfg.path("paths.data_dir") / "phase2"
    text_dir = d / "texts"
    text_dir.mkdir(parents=True, exist_ok=True)
    with open(d / "caps.csv") as fh:
        targets = {r["isin"]: r["name"] for r in csv.DictReader(fh) if r["passes"] == "True"}
    http = PoliteClient(cfg.user_agent)
    batches = dila.list_batches(http, date.today() - timedelta(days=args.days), date.today())
    tmp = cfg.path("paths.data_dir") / "cache" / "dila_tmp"
    events = []
    for b in batches:
        path = dila.fetch_batch(http, b, tmp)
        try:
            with tarfile.open(path, "r:gz") as tf:
                metas = []
                for m in tf:
                    if m.isfile() and m.name.startswith("xml/"):
                        fh = tf.extractfile(m)
                        f = dila.parse_metadata(fh.read(), b.name) if fh else None
                        if f and f.isin in targets:
                            metas.append(f)
                for f in metas:
                    row = {
                        "isin": f.isin,
                        "name": targets[f.isin],
                        "uid": f.uid,
                        "published": f.published,
                        "type_code": f.type_code,
                        "title": f.title,
                        "language": f.language,
                        "batch": b.name,
                        "sha256": "",
                        "text_file": "",
                    }
                    if f.type_code in RELEVANT and f.content_file:
                        try:
                            data = tf.extractfile("pdf/" + f.content_file).read()
                        except (KeyError, AttributeError):
                            data = None
                        if data:
                            doc = raw.put(
                                con,
                                cfg.raw_dir,
                                data,
                                f.content_file.rsplit(".", 1)[-1],
                                "application/pdf",
                            )
                            raw.record_sighting(
                                con,
                                f"dila:{b.name}/{f.content_file}",
                                doc.sha256,
                                "dila",
                                company_id=f.isin,
                                published_at=f.published,
                            )
                            text = pdf_text(data)
                            tf_name = f"{f.uid}.txt"
                            (text_dir / tf_name).write_text(text)
                            row.update(sha256=doc.sha256, text_file=tf_name)
                    events.append(row)
        finally:
            path.unlink(missing_ok=True)
        logger.info("batch_done", batch=b.name, events=len(events))
    with open(d / "events.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(events[0].keys()) if events else ["isin"])
        w.writeheader()
        w.writerows(events)
    print(
        f"{len(batches)} batches, {len(events)} filings for {len(targets)} candidates, "
        f"{sum(1 for e in events if e['text_file'])} with text"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
