"""Shares outstanding for Phase 2 candidates (France).

1. Match IBKR liquid listings to ESMA FIRDS (ISIN, LEI) by normalised name.
2. Share counts from the AMF monthly 'total voting rights and capital' filings (code 006000)
   in DILA batches: each batch is downloaded, filtered to our ISINs, then deleted. The PDF
   is kept in the raw store (provenance) and the count is read with a regex; failures are
   left for an LLM pass, never guessed.
3. Fallback for Euronext Paris names: weighted-average shares implied by the latest ESEF
   report (profit attributable to owners / basic EPS), flagged as approximate.

Run:  scripts/run python -m blindspot.phase2.shares --since 2026-11-01
"""

from __future__ import annotations

import argparse
import csv
import io
import re
import tarfile
import unicodedata
from datetime import date

from pypdf import PdfReader

from blindspot import db, log
from blindspot.config import settings
from blindspot.sources import dila, esef, firds
from blindspot.sources.http import PoliteClient
from blindspot.store import raw

logger = log.get("phase2.shares")
STOP = {
    "sa",
    "se",
    "sas",
    "saca",
    "sca",
    "nv",
    "group",
    "groupe",
    "the",
    "et",
    "de",
    "des",
    "du",
    "compagnie",
    "cie",
    "societe",
    "ste",
    "rg",
    "cci",
    "regr",
    "s",
    "a",
}


def norm(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return " ".join(t for t in s.split() if t not in STOP)


def match(listings: list[dict], universe: list[firds.Instrument]) -> None:
    idx = {}
    for i in universe:
        for n in (i.name, i.short_name or ""):
            k = norm(n.split("/")[0])
            if k:
                idx.setdefault(k, i)
    for row in listings:
        k = norm(row["name"])
        hit = idx.get(k)
        if hit is None:  # prefix match on the first two significant tokens
            toks = k.split()[:2]
            cands = [v for kk, v in idx.items() if toks and kk.split()[: len(toks)] == toks]
            hit = cands[0] if len(cands) == 1 else None
        if hit is None and k:
            first = k.split()[0]
            cands = {v.isin: v for kk, v in idx.items() if kk.split() and kk.split()[0] == first}
            hit = next(iter(cands.values())) if len(cands) == 1 else None
        row.update(
            isin=hit.isin if hit else "",
            lei=hit.lei if hit else "",
            mic=hit.mic if hit else "",
            firds_name=hit.name if hit else "",
        )


NUM = r"(\d{1,3}(?:[   .,]\d{3})+|\d{5,})"
KEYS = [
    r"nombre\s+total\s+d\s*['’]\s*actions",
    r"nombre\s+d\s*['’]\s*actions",
    r"total\s+number\s+of\s+shares",
    r"number\s+of\s+shares",
    r"actions\s+composant\s+le\s+capital",
]  # not "capital social": that is followed by the capital in euros, not a share count


def parse_shares(text: str) -> tuple[int | None, str]:
    t = re.sub(r"\s+", " ", text)
    for key in KEYS:
        for m in re.finditer(key, t, flags=re.I):
            window = t[m.end() : m.end() + 500]
            window = re.sub(r"\b\d{1,2}[/.]\d{1,2}[/.]\d{2,4}\b", " ", window)  # drop dates
            window = re.sub(r"\b(19|20)\d{2}\b", " ", window)  # drop years
            for n in re.finditer(NUM, window):
                v = int(re.sub(r"\D", "", n.group(1)))
                if 100_000 <= v <= 5_000_000_000:
                    return v, t[max(0, m.start() - 40) : m.end() + n.end() + 20]
    return None, ""


def pdf_text(data: bytes) -> str:
    try:
        return "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(data)).pages[:3])
    except Exception:  # noqa: BLE001 - unreadable PDF -> no text, flagged downstream
        return ""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2026-11-01")
    args = ap.parse_args(argv)
    cfg = settings()
    log.configure(cfg.path("paths.log_dir"))
    con = db.connect(cfg.db_file)
    out_dir = cfg.path("paths.data_dir") / "phase2"
    http = PoliteClient(cfg.user_agent)

    listings = []
    for line in (out_dir / "ibkr_liquid_sbf.txt").read_text().splitlines():
        if line and not line.startswith("#"):
            conid, sym, name, band = line.split("|")
            listings.append({"conid": conid, "symbol": sym, "name": name, "band": band})
    universe = [i for i in firds.list_shares(http, ["XPAR", "ALXP"]) if i.cfi.startswith("ES")]
    match(listings, universe)
    targets = {r["isin"]: r for r in listings if r["isin"].startswith("FR")}
    logger.info("matched", listings=len(listings), fr_isin=len(targets))

    found: dict[str, dict] = {}
    batches = dila.list_batches(http, date.fromisoformat(args.since), date.today())
    tmp_dir = cfg.path("paths.data_dir") / "cache" / "dila_tmp"
    for b in batches:
        path = dila.fetch_batch(http, b, tmp_dir)
        try:
            with tarfile.open(path, "r:gz") as tf:
                metas = []
                for m in tf:
                    if m.isfile() and m.name.startswith("xml/"):
                        fh = tf.extractfile(m)
                        f = dila.parse_metadata(fh.read(), b.name) if fh else None
                        if f and f.isin in targets and f.type_code == "006000":
                            metas.append(f)
                for f in metas:
                    try:
                        data = tf.extractfile("pdf/" + f.content_file).read()
                    except (KeyError, AttributeError):
                        continue
                    doc = raw.put(
                        con, cfg.raw_dir, data, f.content_file.rsplit(".", 1)[-1], "application/pdf"
                    )
                    raw.record_sighting(
                        con,
                        f"dila:{b.name}/{f.content_file}",
                        doc.sha256,
                        "dila",
                        company_id=f.isin,
                        published_at=f.published,
                    )
                    shares, snippet = parse_shares(pdf_text(data))
                    prev = found.get(f.isin)
                    if prev is None or (f.published or "") > prev["date"]:
                        found[f.isin] = {
                            "shares": shares,
                            "date": f.published or "",
                            "source": "AMF 006000 filing",
                            "sha256": doc.sha256,
                            "snippet": snippet[:200],
                            "title": f.title,
                        }
        finally:
            path.unlink(missing_ok=True)  # D-016: never keep whole-market batches

    for isin, row in targets.items():  # ESEF fallback (Euronext Paris only)
        if found.get(isin, {}).get("shares") or row["mic"] != "XPAR" or not row["lei"]:
            continue
        try:
            fl = esef.filings_for(http, row["lei"])
            if not fl:
                continue
            latest = max(fl, key=lambda a: a.get("period_end") or "")
            docj = http.get_json(esef.BASE + latest["json_url"])
            pe = latest["period_end"]
            vals = {}
            for fact in docj.get("facts", {}).values():
                d = fact.get("dimensions", {})
                c = d.get("concept")
                if (
                    c
                    in (
                        "ifrs-full:ProfitLossAttributableToOwnersOfParent",
                        "ifrs-full:BasicEarningsLossPerShare",
                    )
                    and esef._undimensioned(fact)
                    and esef._ends_on(d.get("period", ""), pe)
                    and c not in vals
                ):
                    vals[c] = float(fact["value"])
            ni = vals.get("ifrs-full:ProfitLossAttributableToOwnersOfParent")
            eps = vals.get("ifrs-full:BasicEarningsLossPerShare")
            if ni and eps and abs(eps) > 1e-9:
                found[isin] = {
                    "shares": round(ni / eps),
                    "date": pe,
                    "source": "ESEF NI/EPS (weighted avg, approx)",
                    "sha256": latest.get("sha256", ""),
                    "snippet": "",
                    "title": "",
                }
        except Exception as exc:  # noqa: BLE001
            logger.warning("esef_fallback_failed", isin=isin, error=str(exc))

    with open(out_dir / "shares.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "conid",
                "symbol",
                "name",
                "band",
                "isin",
                "lei",
                "mic",
                "firds_name",
                "shares",
                "shares_date",
                "shares_source",
                "doc_sha256",
                "snippet",
            ]
        )
        for r in listings:
            s = found.get(r["isin"], {})
            w.writerow(
                [
                    r["conid"],
                    r["symbol"],
                    r["name"],
                    r["band"],
                    r["isin"],
                    r["lei"],
                    r["mic"],
                    r["firds_name"],
                    s.get("shares") or "",
                    s.get("date", ""),
                    s.get("source", ""),
                    s.get("sha256", ""),
                    s.get("snippet", ""),
                ]
            )
    n_fr = len(targets)
    n_sh = sum(1 for i in targets if found.get(i, {}).get("shares"))
    print(
        f"listings {len(listings)}, FR ISIN matched {n_fr}, shares found {n_sh}, "
        f"batches {len(batches)}, requests {http.requests_made}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
