import numpy as np

from lobbylist.extract import db
from lobbylist.link.assemble import (
    activity_bill_rows,
    bill_granule_rows,
    cited_rin_links,
    fr_window,
    suggestion_rows,
)


def test_fr_window_spans_two_years_back_one_forward():
    assert fr_window(2024, "first_quarter") == ("2022-01-01", "2025-03-31")
    assert fr_window(2021, "fourth_quarter") == ("2019-10-01", "2022-12-31")


def _seed(con):
    con.execute("INSERT INTO filings (filing_uuid, filing_year) VALUES ('f', 2024)")
    con.execute(
        "INSERT INTO activities (activity_id, filing_uuid, ordinal, issue_code, issue_display, description)"
        " VALUES ('f:0', 'f', 0, 'NAT', 'Natural Resources', 'Support enactment of HR 5045; comments on RIN 1235-AA43')"
    )
    con.execute("INSERT INTO crec_granules (granule_id, package_id, congress)"
                " VALUES ('CREC-X-PgH1', 'CREC-X', 118)")
    con.execute("INSERT INTO crec_texts VALUES ('CREC-X-PgH1', 'Debate on H.R. 5045, the Act')")
    con.execute("INSERT INTO crec_granules (granule_id, package_id, congress)"
                " VALUES ('CREC-X-PgH2', 'CREC-X', 117)")
    con.execute("INSERT INTO crec_texts VALUES ('CREC-X-PgH2', 'Earlier H.R. 5045 from another Congress')")
    con.execute("INSERT INTO document_rins VALUES ('2024-00001', '1235-AA43')")


def test_bill_citations_stored_as_both_sides_of_the_join(tmp_path):
    con = db.connect(tmp_path / "t.sqlite")
    _seed(con)

    assert activity_bill_rows(con) == [{"activity_id": "f:0", "congress": 118, "bill": "hr5045"}]
    assert bill_granule_rows(con) == [
        {"congress": 118, "bill": "hr5045", "granule_id": "CREC-X-PgH1"},
        {"congress": 117, "bill": "hr5045", "granule_id": "CREC-X-PgH2"},
    ]
    # joined through (congress, bill), the 117th-Congress granule must not match
    db.insert_tables(con, {"activity_bills": activity_bill_rows(con)})
    db.insert_tables(con, {"bill_granules": bill_granule_rows(con)})
    joined = con.execute(
        "SELECT granule_id FROM activity_bills JOIN bill_granules USING (congress, bill)"
        " WHERE activity_id = 'f:0'"
    ).fetchall()
    assert joined == [("CREC-X-PgH1",)]


def test_cited_rin_links_join_on_shared_rin(tmp_path):
    con = db.connect(tmp_path / "t.sqlite")
    _seed(con)

    links = cited_rin_links(con)

    assert links == [
        {
            "activity_id": "f:0",
            "target_type": "fr_doc",
            "target_id": "2024-00001",
            "method": "cited-rin:1235-AA43",
            "score": None,
            "rank": None,
        }
    ]


def test_suggestion_rows_keep_top_k_with_scores_and_ranks():
    scores = np.array([[0.1, 0.9, 0.5]])

    rows = suggestion_rows(["f:0"], ["d1", "d2", "d3"], scores, "fr_doc", "bm25-fulltext", depth=2)

    assert [(r["target_id"], r["rank"]) for r in rows] == [("d2", 1), ("d3", 2)]
    assert rows[0]["method"] == "suggested:bm25-fulltext"
    assert rows[0]["score"] == 0.9
    assert all(r["activity_id"] == "f:0" for r in rows)
