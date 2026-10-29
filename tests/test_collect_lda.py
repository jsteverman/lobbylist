import json
from pathlib import Path

from lobbylist.collect.lda import KEYED_DELAY_S, collect_filings

FIXTURES = Path(__file__).parent / "fixtures" / "lda"


def _mock_pages(httpx_mock):
    page1 = (FIXTURES / "filings-2024-q1-page1.json").read_text()
    page2 = (FIXTURES / "filings-2024-q1-page2.json").read_text()
    httpx_mock.add_response(
        url="https://lda.gov/api/v1/filings/?filing_year=2024&filing_period=first_quarter",
        text=page1,
    )
    httpx_mock.add_response(url=json.loads(page1)["next"], text=page2)
    return page1, page2


def test_collects_all_pages_verbatim(tmp_path, httpx_mock):
    page1, page2 = _mock_pages(httpx_mock)

    paths = collect_filings(2024, "first_quarter", tmp_path, delay_s=0)

    assert [p.name for p in paths] == ["page-0001.json", "page-0002.json"]
    assert paths[0].read_text() == page1
    assert paths[1].read_text() == page2


def test_identifies_itself_to_the_api(tmp_path, httpx_mock):
    _mock_pages(httpx_mock)

    collect_filings(2024, "first_quarter", tmp_path, delay_s=0)

    for request in httpx_mock.get_requests():
        assert request.headers["User-Agent"] == "lobbylist-dev josh@steverman.org"


def test_throttles_between_requests_but_not_before_the_first(tmp_path, httpx_mock):
    _mock_pages(httpx_mock)
    naps = []

    collect_filings(2024, "first_quarter", tmp_path, delay_s=4.1, sleep=naps.append)

    assert naps == [4.1]


def test_sends_api_key_as_token_header_when_given(tmp_path, httpx_mock):
    _mock_pages(httpx_mock)

    collect_filings(2024, "first_quarter", tmp_path, api_key="sekrit", delay_s=0)

    for request in httpx_mock.get_requests():
        assert request.headers["Authorization"] == "Token sekrit"


def test_sends_no_auth_header_anonymously(tmp_path, httpx_mock):
    _mock_pages(httpx_mock)

    collect_filings(2024, "first_quarter", tmp_path, delay_s=0)

    for request in httpx_mock.get_requests():
        assert "Authorization" not in request.headers


def test_defaults_to_the_faster_keyed_rate_limit(tmp_path, httpx_mock):
    _mock_pages(httpx_mock)
    naps = []

    collect_filings(2024, "first_quarter", tmp_path, api_key="sekrit", sleep=naps.append)

    assert naps == [KEYED_DELAY_S]
