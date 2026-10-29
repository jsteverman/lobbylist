from lobbylist.extract import db
from lobbylist.link.gold import cited_rins, mine_rin_pairs


def test_cited_rins_finds_rin_shaped_ids():
    text = "Comments on RIN 1235-AA43 and docket EPA-HQ-OAR-2021-0317; also H.R. 5045."

    assert cited_rins(text) == {"1235-AA43"}


def test_cited_rins_ignores_docket_shaped_ids():
    assert cited_rins("Monitoring RTID 0648-XD826 and FRL-11833-01-OA") == set()


def test_cited_rins_tolerates_missing_text():
    assert cited_rins(None) == set()


def test_mine_rin_pairs_joins_citations_to_in_slice_documents(tmp_path):
    con = db.connect(tmp_path / "t.sqlite")
    con.execute(
        "INSERT INTO activities (activity_id, filing_uuid, ordinal, issue_code, issue_display, description)"
        " VALUES ('f:0', 'f', 0, 'LBR', 'Labor Issues', 'Comments on RIN 1235-AA43 (worker classification)')"
    )
    con.execute("INSERT INTO document_rins VALUES ('2024-00001', '1235-AA43')")
    con.execute("INSERT INTO document_rins VALUES ('2024-00002', '9999-ZZ99')")

    assert mine_rin_pairs(con) == [("f:0", "1235-AA43", "2024-00001")]
