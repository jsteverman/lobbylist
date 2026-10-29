import json
from pathlib import Path

from lobbylist.collect.fr import collect_documents, first_page_url

FIXTURES = Path(__file__).parent / "fixtures" / "fr"


def _mock_pages(httpx_mock):
    page1 = (FIXTURES / "documents-2024-q1-page1.json").read_text()
    page2 = (FIXTURES / "documents-2024-q1-page2.json").read_text()
    httpx_mock.add_response(url=first_page_url("2024-01-01", "2024-03-31"), text=page1)
    httpx_mock.add_response(url=json.loads(page1)["next_page_url"], text=page2)
    return page1, page2


def test_collects_all_pages_verbatim(tmp_path, httpx_mock):
    page1, page2 = _mock_pages(httpx_mock)

    paths = collect_documents("2024-01-01", "2024-03-31", tmp_path, delay_s=0)

    assert [p.name for p in paths] == ["page-0001.json", "page-0002.json"]
    assert paths[0].read_text() == page1
    assert paths[1].read_text() == page2


def test_stops_when_last_page_has_no_next_key(tmp_path, httpx_mock):
    _mock_pages(httpx_mock)

    paths = collect_documents("2024-01-01", "2024-03-31", tmp_path, delay_s=0)

    assert len(paths) == 2


def test_requests_the_fields_the_default_set_omits(tmp_path, httpx_mock):
    _mock_pages(httpx_mock)

    collect_documents("2024-01-01", "2024-03-31", tmp_path, delay_s=0)

    first_request = httpx_mock.get_requests()[0]
    fields = first_request.url.params.get_list("fields[]")
    for needed in ("raw_text_url", "docket_ids", "regulation_id_numbers"):
        assert needed in fields


def test_identifies_itself_to_the_api(tmp_path, httpx_mock):
    _mock_pages(httpx_mock)

    collect_documents("2024-01-01", "2024-03-31", tmp_path, delay_s=0)

    for request in httpx_mock.get_requests():
        assert request.headers["User-Agent"] == "lobbylist-dev josh@steverman.org"
