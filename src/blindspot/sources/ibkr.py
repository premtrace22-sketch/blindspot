"""IBKR, read-only (SPEC §3.4, §6). Contract resolution only for now (long-only start).
No order code exists or may be added. Needs TWS / IB Gateway running with the API on."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class IbkrContract:
    isin: str
    resolved: bool
    con_id: int | None = None
    symbol: str | None = None
    primary_exchange: str | None = None
    currency: str | None = None
    long_name: str | None = None
    note: str | None = None


def port_open(host: str, port: int, timeout: float = 2.0) -> bool:
    import socket

    with socket.socket() as s:
        s.settimeout(timeout)
        return s.connect_ex((host, port)) == 0


def resolve_isins(
    isins: list[str],
    host: str,
    port: int,
    client_id: int,
    expected_primary: set[str] | None = None,
    timeout: float = 10.0,
) -> list[IbkrContract]:
    from ib_async import IB, Stock

    ib = IB()
    ib.connect(host, port, clientId=client_id, readonly=True, timeout=timeout)
    out: list[IbkrContract] = []
    try:
        for isin in isins:
            c = Stock(secIdType="ISIN", secId=isin, exchange="SMART", currency="EUR")
            details = ib.reqContractDetails(c)
            if not details:
                out.append(IbkrContract(isin, False, note="no contract"))
                continue
            # Prefer the listing on the expected primary exchange (SBF = Euronext Paris).
            pick = next(
                (
                    d
                    for d in details
                    if expected_primary and d.contract.primaryExchange in expected_primary
                ),
                details[0],
            )
            k = pick.contract
            ok = not expected_primary or k.primaryExchange in expected_primary
            out.append(
                IbkrContract(
                    isin,
                    ok,
                    k.conId,
                    k.symbol,
                    k.primaryExchange,
                    k.currency,
                    pick.longName,
                    None if ok else "primary exchange mismatch",
                )
            )
    finally:
        ib.disconnect()
    return out


@dataclass
class BarsCheck:
    isin: str
    ok: bool
    bars: int = 0
    first: str | None = None
    last: str | None = None
    median_traded_value_eur: float | None = None
    error: str | None = None


def daily_bars_check(
    con_ids: dict[str, int],
    host: str,
    port: int,
    client_id: int,
    duration: str = "3 M",
    pause_seconds: float = 11.0,
    market_data_type: int = 1,
) -> list[BarsCheck]:
    """Request daily TRADES bars per contract and compute median daily traded value
    (close x volume, an approximation until we have VWAP). Pacing: IBKR allows ~60
    historical requests per 10 minutes, so pause between requests."""
    import statistics
    import time

    from ib_async import IB, Contract

    ib = IB()
    ib.connect(host, port, clientId=client_id, readonly=True, timeout=10)
    ib.reqMarketDataType(market_data_type)  # 1 live, 3 delayed
    errors: dict[int, str] = {}

    def _on_error(req_id, code, msg, contract=None, *_rest):
        errors[contract.conId if contract else req_id] = f"{code}: {msg}"

    ib.errorEvent += _on_error
    out: list[BarsCheck] = []
    try:
        for isin, con_id in con_ids.items():
            c = Contract(conId=con_id, exchange="SMART")
            ib.qualifyContracts(c)
            bars = ib.reqHistoricalData(
                c,
                endDateTime="",
                durationStr=duration,
                barSizeSetting="1 day",
                whatToShow="TRADES",
                useRTH=True,
                formatDate=1,
                timeout=30,
            )
            if bars:
                tv = [b.close * b.volume for b in bars if b.volume and b.volume > 0]
                out.append(
                    BarsCheck(
                        isin,
                        True,
                        len(bars),
                        str(bars[0].date),
                        str(bars[-1].date),
                        statistics.median(tv) if tv else None,
                    )
                )
            else:
                out.append(BarsCheck(isin, False, error=errors.get(con_id, "no bars")))
            time.sleep(pause_seconds)
    finally:
        ib.disconnect()
    return out
