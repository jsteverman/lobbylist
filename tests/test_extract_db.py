import json
from pathlib import Path

from lobbylist.extract import db, fr, lda

FIXTURES = Path(__file__).parent / "fixtures"


def _load_all(con):
    for source, fixture in ((lda, "lda/filings-2024-q1-page1.json"), (fr, "fr/documents-2024-q1-page1.json")):
        tables = source.extract_page(json.loads((FIXTURES / fixture).read_text()))
        db.insert_tables(con, tables)
    con.commit()


def test_round_trip_through_sqlite(tmp_path):
    con = db.connect(tmp_path / "test.sqlite")
    _load_all(con)

    counts = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in db.TABLES}

    assert counts == {
        "filings": 2,
        "activities": 3,
        "activity_lobbyists": 7,
        "activity_entities": 0,
        "documents": 2,
        "document_agencies": 4,
        "document_dockets": 3,
        "document_rins": 0,
        "document_texts": 0,
        "crec_granules": 0,
        "crec_texts": 0,
        "links": 0,
        "activity_bills": 0,
        "bill_granules": 0,
    }


def test_values_survive_verbatim(tmp_path):
    con = db.connect(tmp_path / "test.sqlite")
    _load_all(con)

    description = con.execute(
        "SELECT description FROM activities WHERE activity_id = ?",
        ("295a9fd5-5775-4a38-b8d3-8897973ab6cd:0",),
    ).fetchone()[0]
    assert description == "Support enactment of HR 5045, S.2620"

    docket = con.execute(
        "SELECT docket_id FROM document_dockets WHERE document_number = '2024-06762'"
    ).fetchone()[0]
    assert docket == "RTID 0648-XD826"


def test_reloading_is_idempotent(tmp_path):
    con = db.connect(tmp_path / "test.sqlite")
    _load_all(con)
    _load_all(con)

    assert con.execute("SELECT count(*) FROM filings").fetchone()[0] == 2
    assert con.execute("SELECT count(*) FROM documents").fetchone()[0] == 2
    assert con.execute("SELECT count(*) FROM activity_lobbyists").fetchone()[0] == 7
    assert con.execute("SELECT count(*) FROM document_agencies").fetchone()[0] == 4
