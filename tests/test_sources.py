from blindspot.phase1.source_test import is_ordinary_share
from blindspot.sources import esef, firds, infofi


class FakeHttp:
    def __init__(self, pages):
        self.pages = list(pages)
        self.calls = []

    def get_json(self, url, params=None):
        self.calls.append((url, params))
        return self.pages.pop(0)


def test_esef_headline_picks_undimensioned_period_end_value():
    doc = {
        "facts": {
            "f1": {
                "value": "120.5",
                "dimensions": {
                    "concept": "ifrs-full:Revenue",
                    "entity": "lei:X",
                    "period": "2024-01-01T00:00:00/2025-01-01T00:00:00",
                    "unit": "iso4217:EUR",
                },
            },
            "f2": {
                "value": "999",
                "dimensions": {  # segment value must be ignored
                    "concept": "ifrs-full:Revenue",
                    "entity": "lei:X",
                    "ifrs-full:SegmentsAxis": "a",
                    "period": "2024-01-01T00:00:00/2025-01-01T00:00:00",
                },
            },
            "f3": {
                "value": "100",
                "dimensions": {  # prior year must be ignored
                    "concept": "ifrs-full:Revenue",
                    "entity": "lei:X",
                    "period": "2023-01-01T00:00:00/2024-01-01T00:00:00",
                },
            },
            "f4": {
                "value": "55",
                "dimensions": {
                    "concept": "ifrs-full:Equity",
                    "entity": "lei:X",
                    "period": "2025-01-01T00:00:00",
                },
            },
        }
    }
    h = esef.headline_facts(doc, "2024-12-31")
    assert h["revenue"] == 120.5 and h["equity"] == 55 and h["cash"] is None


def test_infofi_categorises_and_finds_latest_voting_rights():
    rows = [
        {
            "informationdeposee_inf_stp_pri": "001001",
            "informationdeposee_inf_dat_emt": "2026-11-20",
            "identificationsociete_iso_nom_soc": "ACME",
        },
        {
            "informationdeposee_inf_stp_pri": "006000",
            "informationdeposee_inf_dat_emt": "2026-11-05",
            "url_de_recuperation": "https://x/vr.pdf",
        },
        {
            "informationdeposee_inf_stp_pri": "006000",
            "informationdeposee_inf_dat_emt": "2026-10-05",
        },
        {
            "informationdeposee_inf_stp_pri": "002003",
            "informationdeposee_inf_dat_emt": "2026-09-20",
        },
    ]
    http = FakeHttp([{"results": rows, "total_count": 4}])
    s = infofi.summarise(http, "FR0000000001", "2025-11-28")
    assert s.total_12m == 4 and s.issuer_name == "ACME"
    assert s.by_category == {
        "inside_information": 1,
        "voting_rights_capital": 2,
        "half_year_report": 1,
    }
    assert s.latest_voting_rights == "2026-11-05"
    assert 'identificationsociete_iso_cd_isi="FR0000000001"' in http.calls[0][1]["where"]


def test_firds_pagination():
    doc = {"isin": "FR1", "lei": "L", "gnr_full_name": "A", "mic": "XPAR", "gnr_cfi_code": "ESVUFN"}
    http = FakeHttp(
        [
            {"response": {"numFound": 2, "docs": [doc]}},
            {"response": {"numFound": 2, "docs": [{**doc, "isin": "FR2"}]}},
        ]
    )
    out = firds.list_shares(http, ["XPAR"], page=1)
    assert [i.isin for i in out] == ["FR1", "FR2"] and len(http.calls) == 2


def test_ordinary_share_filter():
    base = dict(
        lei="L",
        name="n",
        short_name=None,
        mic="XPAR",
        currency="EUR",
        trading_start=None,
        status="UNCH",
    )
    assert is_ordinary_share(firds.Instrument(isin="FR1", cfi="ESVUFN", **base))
    assert not is_ordinary_share(firds.Instrument(isin="BE1", cfi="ESVUFN", **base))
    assert not is_ordinary_share(firds.Instrument(isin="FR1", cfi="EPNXXX", **base))


def test_dila_metadata_parse():
    from blindspot.sources import dila

    xml = b"""<?xml version="1.0"?>
<UniteInformation UIN_IDT_UIN="082465_20261127">
  <identificationSociete ISO_NOM_SOC="ACME" ISO_CD_ISI="FR0013398997" ISO_CD_LEI="969500X"/>
  <InformationDeposee INF_DAT_EMT="2026-11-27T18:00:00+01:00" INF_STP_PRI="006000"
     INF_TIT_INF="Nombre total de droits de vote" INF_LNG_INF="FR"/>
  <FichierDeContenu INF_FIC_NOM="ACT/2026/11/FCACT082465_20261127.pdf"/>
</UniteInformation>"""
    f = dila.parse_metadata(xml, "amf-gz_27112026_1905.tar.gz")
    assert (f.isin, f.type_code, f.issuer) == ("FR0013398997", "006000", "ACME")
    assert f.content_file.endswith(".pdf") and f.published.startswith("2026-11-27")
    m = dila.BATCH_RE.search("x amf-gz_27112026_1905.tar.gz y")
    assert m.groups() == ("27", "11", "2026", "19", "05")
