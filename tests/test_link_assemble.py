import numpy as np

from lobbylist.extract import db
from lobbylist.link.assemble import cited_bill_links, cited_rin_links, suggestion_rows


def _seed(con):
    con.execute(
        "INSERT INTO activities (activity_id, filing_uuid, ordinal, issue_code, issue_display, description)"
        " VALUES ('f:0', 'f', 0, 'NAT', 'Natural Resources', 'Support enactment of HR 5045; comments on RIN 1235-AA43')"
    )
    con.execute("INSERT INTO crec_granules (granule_id, package_id) VALUES ('CREC-X-PgH1', 'CREC-X')")
    con.execute("INSERT INTO crec_texts VALUES ('CREC-X-PgH1', 'Debate on H.R. 5045, the Act')")
    con.execute("INSERT INTO crec_granules (granule_id, package_id) VALUES ('CREC-X-PgH2', 'CREC-X')")
    con.execute("INSERT INTO crec_texts VALUES ('CREC-X-PgH2', 'Unrelated proceedings about S. 99')")
    con.execute("INSERT INTO document_rins VALUES ('2024-00001', '1235-AA43')")


def test_cited_bill_links_join_on_shared_citation(tmp_path):
    con = db.connect(tmp_path / "t.sqlite")
    _seed(con)

    links = cited_bill_links(con)

    assert links == [
        {
            "activity_id": "f:0",
            "target_type": "crec_granule",
            "target_id": "CREC-X-PgH1",
            "method": "cited-bill:hr5045",
            "score": None,
            "rank": None,
        }
    ]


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
