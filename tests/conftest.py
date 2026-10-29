import json
from pathlib import Path

import pytest

from lobbylist.extract import db, fr, lda

FIXTURES = Path(__file__).parent / "fixtures"

PAGES = (
    (lda, "lda/filings-2024-q1-page1.json"),
    (lda, "lda/filings-2024-q1-page2.json"),
    (fr, "fr/documents-2024-q1-page1.json"),
    (fr, "fr/documents-2024-q1-page2.json"),
)


@pytest.fixture
def fixture_db(tmp_path):
    con = db.connect(tmp_path / "fixture.sqlite")
    for source, fixture in PAGES:
        page = json.loads((FIXTURES / fixture).read_text())
        db.insert_tables(con, source.extract_page(page))
    con.commit()
    return con
