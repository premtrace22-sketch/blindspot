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


def test_bank_flow_filter_catches_dotted_names():
    from blindspot.situations.detect import is_bank_flow

    assert is_bank_flow("J.P. Morgan Chase & Co.")
    assert is_bank_flow("JP Morgan Chase & Co.")
    assert is_bank_flow("The Goldman Sachs Group, Inc.")
    assert is_bank_flow("BNP Paribas")
    assert is_bank_flow("UBS Group AG")
    assert not is_bank_flow("BNP Paribas Développement")
    assert not is_bank_flow("BNP Paribas Asset Management")
    assert not is_bank_flow("Subsidiary holding of the founder")  # "ubs" inside a word
    assert not is_bank_flow("Concert familial Nonancourt")
    assert not is_bank_flow(None)


def test_excess_vs_control():
    from blindspot.backtest.event_study import excess

    r = excess([0.05, 0.07, 0.06], [0.0, 0.01, -0.01, 0.0])
    assert r["n"] == 3 and r["excess_pct"] == 6.0 and r["t"] > 5
    assert excess([0.05], [0.0, 0.0]) == {"n": 1}


def test_price_json_checks(tmp_path):
    import json

    from blindspot.backtest.prices_json import parse

    ok = tmp_path / "1.json"
    ok.write_text(
        json.dumps(
            {
                "time": ["2026-06-01T07:00:00Z", "2026-06-02T07:00:00Z"],
                "close": [2.5, 2.6],
                "volume": [10, 20],
            }
        )
    )
    bars, ca, err = parse(ok)
    assert err is None and bars == [("2026-06-01", 2.5, "10"), ("2026-06-02", 2.6, "20")]
    bad = tmp_path / "2.json"
    bad.write_text(json.dumps({"time": ["2026-06-01T07:00:00Z"], "close": [2.5, 2.6]}))
    assert parse(bad)[2].startswith("array lengths differ")
    unordered = tmp_path / "3.json"
    unordered.write_text(
        json.dumps(
            {
                "time": ["2026-06-02T07:00:00Z", "2026-06-01T07:00:00Z"],
                "close": [2.5, 2.6],
                "volume": [1, 1],
            }
        )
    )
    assert parse(unordered)[2] == "dates not strictly increasing"


def test_equal_weight_benchmark():
    from blindspot.backtest.prices_json import equal_weight

    rows = [
        ("a", "2026-06-01", 10.0, ""),
        ("a", "2026-06-02", 11.0, ""),  # +10%
        ("b", "2026-06-01", 20.0, ""),
        ("b", "2026-06-02", 19.0, ""),  # -5%
        ("c", "2026-06-01", 5.0, ""),
        ("c", "2026-06-02", 50.0, ""),  # +900%: corporate action, left out
    ]
    out = equal_weight(rows)
    assert out[0] == ("2026-06-01", 100.0)
    assert out[1] == ("2026-06-02", 102.5)


def test_open_entry_feed_timing_buckets():
    from blindspot.backtest.open_entry import batch_time, bucket

    # batch names carry UTC time
    assert batch_time("amf-gz_30112026_0700.tar.gz").isoformat() == "2026-11-30T07:00:00+00:00"
    # evening release, batch at 21:00 UTC the day before: visible to the 07:42 run
    assert (
        bucket("2026-11-26T17:45:00+01:00", "amf-gz_26112026_2100.tar.gz", "2026-11-27")
        == "in feed by 07:40"
    )
    # 07:00 Paris release, batch at 07:00 UTC = 08:00 Paris: too late for the run
    assert (
        bucket("2026-11-27T07:00:00+01:00", "amf-gz_27112026_0700.tar.gz", "2026-11-27")
        == "before open, feed too late"
    )
    # intraday release: excluded
    assert bucket("2026-11-27T11:00:00+01:00", "amf-gz_27112026_1300.tar.gz", "2026-11-27") is None


def test_open_entry_measures():
    from blindspot.backtest.open_entry import measures

    dates = ["d0", "d1", "d2"]
    series = {"d0": (10.0, 10.0), "d1": (11.0, 12.1), "d2": (12.1, 12.1)}
    oc = {"d0": 0.0, "d1": 0.0, "d2": 0.0}
    cc = {"d0": 0.0, "d1": 0.0, "d2": 0.0}
    gap = {"d0": 0.0, "d1": 0.0, "d2": 0.0}
    m = measures(series, dates, 1, oc, cc, gap)
    assert round(m["gap_missed"], 6) == 0.1  # 10 -> 11 at the open
    assert round(m["open_to_close_d0"], 6) == 0.1  # 11 -> 12.1
    assert m["open_to_close_d5"] is None  # beyond the data


def test_self_tender_detection():
    from blindspot.backtest.offers import is_self_tender

    own = [{"offer": {"offeror": "Unify Group"}}]
    parent = [{"offer": {"offeror": "North Atlantic France"}}]
    assert is_self_tender("UNIFY GROUP", own)
    assert not is_self_tender("NORTH ATLANTIC ENERGIES", parent)
    assert not is_self_tender("LUMIBIRD", [{"offer": {"offeror": "Thales"}}])
    assert not is_self_tender("LUMIBIRD", [{"offer": None}])


def test_ir_website_scoring_prefers_company_domain():
    from blindspot.sources.ir.websites import registrable, score_domains

    texts = [
        "Contacts presse: www.communications.group. Plus d'informations sur www.figeac-aero.com",
        "www.figeac-aero.com - investisseurs: invest.figeac-aero.com; www.actusnews.com",
        "Agence: communications.group",
    ]
    ranked = score_domains("FIGEAC-AERO", texts)
    assert ranked[0][0] == "figeac-aero.com"
    assert all("actusnews" not in d for d, *_ in ranked)
    assert registrable("invest.quadient.com") == "quadient.com"


def test_ir_link_scoring_whole_words():
    from blindspot.sources.ir.mapper import has_word, link_score, parse

    assert has_word("finance", "espace finance")
    assert not has_word("finance", "financement libyen")
    assert has_word("shareholder", "our shareholders")
    html = (
        "<html><title>Acme SA</title><a href='/investisseurs/'>Investisseurs</a>"
        "<a href='/news/financement-libyen'>Financement</a><a href='mailto:x@y.z'>m</a></html>"
    )
    p = parse(html, "https://www.acme.fr/")
    assert ("https://www.acme.fr/investisseurs/", "Investisseurs") in p.links
    assert all(not u.startswith("mailto") for u, _ in p.links)
    words = ("investisseur", "finance")
    assert link_score("https://www.acme.fr/investisseurs/", "Investisseurs", words) >= 3
    assert link_score("https://www.acme.fr/news/financement-libyen", "Financement", words) == 0


def test_ir_guesses_and_strict_name_check():
    from blindspot.sources.ir.mapper import guesses, names_company_strictly, parse

    g = guesses("FIGEAC-AERO")
    assert "figeac-aero.com" in g and "figeacaero.com" in g
    hi = parse("<title>HighCo - activation marketing</title>", "https://highco.com/")
    assert names_company_strictly(hi, "HIGH CO")
    other = parse("<title>Drones et loisirs</title>", "https://tonner.com/")
    assert not names_company_strictly(other, "TONNER DRONES")  # both tokens must be in title
    # a guessed site passing the name check must still show an IR page (map_company)


def test_find_ir_uses_finance_host_and_link_text():
    from blindspot.sources.ir.mapper import find_ir, parse

    class FakeSite:
        def __init__(self, domain):
            self.domain = domain

        def fetch(self, url):
            return None

    home = parse("<a href='/fr/p/12'>Finance</a>", "https://www.acme.fr/")
    assert (
        find_ir(FakeSite("acme.fr"), "https://www.acme.fr/", home, [])
        == "https://www.acme.fr/fr/p/12"
    )
    fin = parse("<a href='/x'>x</a>", "https://www.boironfinance.fr/")
    assert find_ir(FakeSite("boironfinance.fr"), "https://www.boironfinance.fr/", fin, []) == (
        "https://www.boironfinance.fr/"
    )
    assert (
        find_ir(
            FakeSite("vente-unique.com"),
            "https://www.vente-unique.com/",
            fin,
            ["bourse.vente-unique.com"],
        )
        == "https://bourse.vente-unique.com/"
    )


def test_http_no_retry_on_unknown_host():
    import httpx

    from blindspot.sources.http import _transient

    assert not _transient(httpx.ConnectError("[Errno 8] nodename nor servname provided"))
    assert _transient(httpx.ConnectError("[Errno 54] Connection reset by peer"))
    assert _transient(httpx.ReadTimeout("timed out"))


def test_llm_fill_only_uses_listed_links():
    from blindspot.sources.ir.llm_fill import PageChoice, apply_choice, clean_domain

    assert clean_domain("https://www.Groupe-TF1.fr/investisseurs") == "groupe-tf1.fr"
    assert clean_domain("not a domain") is None
    links = [("https://acme.fr/finance/", "Finance"), ("https://acme.fr/finance/cp", "Communiqués")]
    m = {"ir_page": None, "pages": {"reports": "https://acme.fr/docs"}}
    filled = apply_choice(
        m, PageChoice(ir_page=1, press_releases=2, reports=1, calendar=9), links, "v1"
    )
    assert m["ir_page"] == "https://acme.fr/finance/"
    assert m["pages"]["press_releases"] == "https://acme.fr/finance/cp"
    assert m["pages"]["reports"] == "https://acme.fr/docs"  # rules-found page kept
    assert "calendar" not in m["pages"]  # index 9 is not in the list: ignored
    assert filled == ["ir_page", "press_releases"]
