from pathlib import Path

from lobbylist.extract.fr_text import unwrap_gpo_text

FIXTURE = (Path(__file__).parent / "fixtures" / "fr" / "fulltext-2024-06765-trimmed.txt").read_text()


def test_strips_html_wrapper_and_inline_tags():
    text = unwrap_gpo_text(FIXTURE)

    assert text.startswith("[Federal Register Volume 89")
    assert "<" not in text
    assert "www.gpo.gov" in text  # anchor text survives, tag does not


def test_body_content_is_preserved():
    text = unwrap_gpo_text(FIXTURE)

    assert "FR Doc No: 2024-06765" in text


def test_tolerates_missing_pre_wrapper():
    assert unwrap_gpo_text("plain text, no markup") == "plain text, no markup"
