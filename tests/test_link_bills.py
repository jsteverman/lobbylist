from lobbylist.link.bills import cited_bills, congress_for_year


def test_congress_for_year():
    assert congress_for_year(2021) == 117
    assert congress_for_year(2022) == 117
    assert congress_for_year(2023) == 118
    assert congress_for_year(2024) == 118
    assert congress_for_year(2009) == 111  # the original LobbyList's Congress


def test_common_house_and_senate_forms():
    text = "Support enactment of HR 5045, S.2620 and H.R. 788; oppose S. 1339."

    assert cited_bills(text) == {"hr5045", "s2620", "hr788", "s1339"}


def test_resolution_forms_are_distinguished_from_bills():
    text = "H.J. Res. 98, S.J.RES. 42, H. Con. Res. 30, S. Res. 17, H. Res. 5"

    assert cited_bills(text) == {"hjres98", "sjres42", "hconres30", "sres17", "hres5"}


def test_us_highway_and_route_numbers_are_not_senate_bills():
    assert cited_bills("funding for U.S. 50 corridor improvements") == set()
    assert cited_bills("improvements along U. S. 287") == set()


def test_lowercase_and_spacing_variants():
    assert cited_bills("h.r.2882 and s. 4361") == {"hr2882", "s4361"}


def test_no_citations_no_matches():
    assert cited_bills("Issues related to cross-border trade.") == set()
    assert cited_bills(None) == set()
