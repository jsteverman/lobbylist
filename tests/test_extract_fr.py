import json
from pathlib import Path

from lobbylist.extract.fr import extract_page

FIXTURES = Path(__file__).parent / "fixtures" / "fr"


def test_extraction_matches_hand_labels():
    page = json.loads((FIXTURES / "documents-2024-q1-page1.json").read_text())
    labels = json.loads((FIXTURES / "labels-page1.json").read_text())

    assert extract_page(page) == labels


def test_second_fixture_page_extracts_cleanly():
    page = json.loads((FIXTURES / "documents-2024-q1-page2.json").read_text())

    tables = extract_page(page)

    assert len(tables["documents"]) == 2
    assert all(d["document_number"] for d in tables["documents"])
