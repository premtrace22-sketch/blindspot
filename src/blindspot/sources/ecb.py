"""ECB euro reference rates (free, official API; D-041). Cached once per day."""

from __future__ import annotations

import csv
import io
from datetime import date

from blindspot.config import Settings
from blindspot.sources.http import PoliteClient

URL = (
    "https://data-api.ecb.europa.eu/service/data/EXR/D.USD+GBP+CHF+SEK+NOK+DKK.EUR.SP00.A"
    "?lastNObservations=1&format=csvdata"
)


def rates(cfg: Settings) -> dict[str, float]:
    """Units of currency per 1 EUR, e.g. {'USD': 1.0957}. Cached in data/fx_<date>.csv."""
    cache = cfg.path("paths.data_dir") / f"fx_{date.today().isoformat()}.csv"
    if not cache.exists():
        text = PoliteClient(cfg.user_agent).get(URL).text
        cache.write_text(text)
    out = {"EUR": 1.0}
    for r in csv.DictReader(io.StringIO(cache.read_text())):
        try:
            out[r["CURRENCY"]] = float(r["OBS_VALUE"])
        except (KeyError, ValueError):
            continue
    return out


def to_eur(amount: float, currency: str, fx: dict[str, float]) -> float | None:
    per_eur = fx.get(currency.upper())
    return amount / per_eur if per_eur else None
