import json
from pathlib import Path

from lobbylist.extract.crec import extract_granules

FIXTURES = Path(__file__).parent / "fixtures" / "crec"


def test_extraction_matches_hand_labels():
    mods = (FIXTURES / "mods-2024-01-10-trimmed.xml").read_text()
    labels = json.loads((FIXTURES / "labels-mods.json").read_text())

    assert extract_granules(mods) == labels
