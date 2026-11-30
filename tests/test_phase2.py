import pytest

from blindspot.phase2.prescore import metrics, pct_ranks
from blindspot.phase2.shares import norm, parse_shares


def test_metrics_arithmetic():
    caps = {"mcap_eur_m": "200"}
    fu = {
        "revenue_cur": "110",
        "revenue_prev": "100",
        "ebit_cur": "11",
        "ebit_prev": "8",
        "net_income_cur": "8",
        "equity_cur": "60",
        "cfo_cur": "14",
        "capex_cur": "-3",
        "capex_intang_cur": "-1",
        "debt_nc_cur": "20",
        "debt_c_cur": "5",
        "cash_cur": "15",
    }
    m = metrics(caps, fu)
    # values are in EUR units in ESEF; mcap is EUR m -> scaled; use raw units consistently
    assert m["rev_growth"] == pytest.approx(0.10)
    assert m["ebit_margin"] == pytest.approx(0.10)
    assert m["margin_change_pp"] == pytest.approx(2.0)
    assert m["incremental_margin"] == pytest.approx(0.3)
    assert m["net_debt"] == pytest.approx(10)
    assert m["fcf"] == pytest.approx(10)
    assert m["roce"] == pytest.approx(11 / 70)
    assert m["fcf_conversion"] == pytest.approx(1.25)


def test_missing_values_stay_none():
    m = metrics({"mcap_eur_m": ""}, {"revenue_cur": "100"})
    assert m["rev_growth"] is None and m["ev_ebit"] is None and m["fcf_yield"] is None


def test_pct_ranks_direction():
    r = pct_ranks({"a": 5.0, "b": 10.0, "c": 20.0}, direction=-1)  # lower is better
    assert r["a"] == 100 and r["c"] == 0


def test_name_normalisation_and_parse():
    assert norm("WAVESTONE SA") == norm("Wavestone") == "wavestone"
    assert parse_shares("Nombre total d'actions : 1.234.567 au 31/10/2026")[0] == 1234567


def test_pct_parsing():
    from blindspot.phase2.signals import pct

    assert pct("+12,4 %") == 12.4
    assert pct("-3.1%") == -3.1
    assert pct("−0,5 %") == -0.5
    assert pct("en hausse de 8 % à taux constants") == 8.0
    assert pct("stable") is None


def test_event_study_day0_and_windows():
    from blindspot.backtest.event_study import day0_index, window_return

    dates = ["2026-10-27", "2026-10-28", "2026-10-29", "2026-10-30"]
    # after the close -> next session; before the open -> same day
    assert day0_index("2026-10-28T18:00:00+01:00", dates) == 2
    assert day0_index("2026-10-28T07:30:00+01:00", dates) == 1
    assert day0_index("2026-10-31T10:00:00+01:00", dates) is None  # Saturday, no later data
    s = [100.0, 110.0, 121.0, 121.0]
    assert window_return(s, 1, 0, 1) == pytest.approx(0.21)  # ref close idx0 -> idx2
    assert window_return(s, 1, 2, 2) == pytest.approx(0.0)  # idx2 -> idx3
    assert window_return(s, 2, 2, 5) is None  # beyond data


def test_parse_french_numbers():
    from blindspot.situations.parse import euro_range, euros, percent

    assert euros("au prix de 12,50 € par action") == 12.5
    assert euros("EUR 1 234,5 million") == 1234.5
    assert euros("€18.75") == 18.75
    assert percent("une prime de 32,4 %") == 32.4
    assert percent("-3,1%") == -3.1
    assert percent("28,95 % du capital") == 28.95
    assert euro_range("entre 14,0 € et 16,5 €") == (14.0, 16.5)
    assert euro_range("valeur de 22 €") == (22.0, 22.0)


def test_amount_eur():
    from blindspot.situations.parse import amount_eur

    assert amount_eur("au moins 50 millions d'euros") == 50e6
    assert amount_eur("€1.2bn") == 1.2e9
    assert amount_eur("300 M€") == 300e6
    assert amount_eur("2,5 milliards d'euros") == 2.5e9
    assert amount_eur("50") is None


def test_amount_with_currency_and_fx():
    from blindspot.situations.parse import amount_with_currency
    from blindspot.sources.ecb import to_eur

    assert amount_with_currency("a minimum of $53 million") == (53e6, "USD")
    assert amount_with_currency("au moins 50 millions d'euros") == (50e6, "EUR")
    assert to_eur(53e6, "USD", {"USD": 1.0957}) == pytest.approx(53e6 / 1.0957)
