"""DILA open-data bulk feed of AMF regulated information (echanges.dila.gouv.fr/OPENDATA/AMF).

Same content as info-financiere.gouv.fr (whose robots.txt disallows /api/ for generic
crawlers), published as several tar.gz batches per day: amf-gz_DDMMYYYY_HHMM.tar.gz.
Each batch holds one metadata XML per filing (issuer ISIN/LEI, timestamp, type code,
title) plus the filed document (usually PDF). Licence Ouverte 2.0.
"""

from __future__ import annotations

import io
import re
import tarfile
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from blindspot.sources.http import PoliteClient

BASE = "https://echanges.dila.gouv.fr/OPENDATA/AMF/"
BATCH_RE = re.compile(r"amf-gz_(\d{2})(\d{2})(\d{4})_(\d{2})(\d{2})\.tar\.gz")


@dataclass(frozen=True)
class Batch:
    name: str
    at: datetime


@dataclass(frozen=True)
class Filing:
    uid: str
    isin: str | None
    lei: str | None
    issuer: str | None
    published: str | None
    type_code: str | None
    title: str | None
    language: str | None
    content_file: str | None
    batch: str


def list_batches(http: PoliteClient, start: date, end: date) -> list[Batch]:
    html = http.get(BASE).text
    out = {}
    for m in BATCH_RE.finditer(html):
        dd, mm, yyyy, hh, mi = m.groups()
        at = datetime(int(yyyy), int(mm), int(dd), int(hh), int(mi))
        if start <= at.date() <= end:
            out[m.group(0)] = Batch(m.group(0), at)
    return sorted(out.values(), key=lambda b: b.at)


def fetch_batch(http: PoliteClient, batch: Batch, cache_dir: Path) -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / batch.name
    if not target.exists():
        data = http.get(BASE + batch.name, timeout=120).content
        tmp = target.with_suffix(".part")
        tmp.write_bytes(data)
        tmp.replace(target)
    return target


def parse_metadata(xml_bytes: bytes, batch: str) -> Filing:
    root = ET.fromstring(xml_bytes)
    soc = root.find("identificationSociete")
    inf = root.find("InformationDeposee")
    fic = root.find("FichierDeContenu")

    def attr(el, name):
        v = el.get(name) if el is not None else None
        return v or None

    return Filing(
        uid=root.get("UIN_IDT_UIN", ""),
        isin=attr(soc, "ISO_CD_ISI"),
        lei=attr(soc, "ISO_CD_LEI"),
        issuer=attr(soc, "ISO_NOM_SOC"),
        published=attr(inf, "INF_DAT_EMT"),
        type_code=attr(inf, "INF_STP_PRI"),
        title=attr(inf, "INF_TIT_INF"),
        language=attr(inf, "INF_LNG_INF"),
        content_file=attr(fic, "INF_FIC_NOM"),
        batch=batch,
    )


def iter_filings(tar_path: Path) -> Iterator[Filing]:
    """Metadata only. Malformed members are skipped, never guessed."""
    with tarfile.open(tar_path, "r:gz") as tf:
        for member in tf:
            if not (
                member.isfile() and member.name.startswith("xml/") and member.name.endswith(".xml")
            ):
                continue
            fh = tf.extractfile(member)
            if fh is None:
                continue
            try:
                yield parse_metadata(fh.read(), tar_path.name)
            except ET.ParseError:
                continue


def read_content(tar_path: Path, content_file: str) -> bytes | None:
    """Bytes of the filed document (e.g. pdf/ACT/2026/11/FC...pdf) from a cached batch."""
    with tarfile.open(tar_path, "r:gz") as tf:
        for prefix in ("pdf/", ""):
            try:
                fh = tf.extractfile(prefix + content_file)
            except KeyError:
                continue
            if fh is not None:
                return io.BytesIO(fh.read()).getvalue()
    return None
