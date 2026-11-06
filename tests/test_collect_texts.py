from pathlib import Path

from lobbylist.collect.texts import collect_texts

FIXTURE_BODY = (Path(__file__).parent / "fixtures" / "fr" / "fulltext-2024-06765-trimmed.txt").read_text()

URL_A = "https://www.federalregister.gov/documents/full_text/text/2024/03/29/2024-06765.txt"
URL_B = "https://www.federalregister.gov/documents/full_text/text/2024/03/29/2024-06762.txt"


def test_writes_each_text_verbatim(tmp_path, httpx_mock):
    httpx_mock.add_response(url=URL_A, text=FIXTURE_BODY)
    httpx_mock.add_response(url=URL_B, text="other body")

    written, errors = collect_texts(
        [("2024-06765", URL_A), ("2024-06762", URL_B)], tmp_path, delay_s=0
    )

    assert [p.name for p in written] == ["2024-06765.txt", "2024-06762.txt"]
    assert (tmp_path / "2024-06765.txt").read_text() == FIXTURE_BODY
    assert errors == []


def test_skips_already_fetched_documents(tmp_path, httpx_mock):
    (tmp_path / "2024-06765.txt").write_text("already here")

    written, errors = collect_texts([("2024-06765", URL_A)], tmp_path, delay_s=0)

    assert written == [] and errors == []
    assert (tmp_path / "2024-06765.txt").read_text() == "already here"
    assert httpx_mock.get_requests() == []


def test_retries_transient_failures_with_backoff(tmp_path, httpx_mock):
    httpx_mock.add_response(url=URL_A, status_code=503)
    httpx_mock.add_response(url=URL_A, text="recovered")
    naps = []

    written, errors = collect_texts([("2024-06765", URL_A)], tmp_path, delay_s=0, sleep=naps.append)

    assert errors == []
    assert (tmp_path / "2024-06765.txt").read_text() == "recovered"
    assert 5.0 in naps  # backed off before the retry


def test_gives_up_after_exhausting_retries(tmp_path, httpx_mock):
    for _ in range(3):
        httpx_mock.add_response(url=URL_A, status_code=503)

    written, errors = collect_texts([("2024-06765", URL_A)], tmp_path, delay_s=0, sleep=lambda _: None)

    assert errors == [("2024-06765", 503)]
    assert not (tmp_path / "2024-06765.txt").exists()


def test_records_errors_and_continues(tmp_path, httpx_mock):
    httpx_mock.add_response(url=URL_A, status_code=404)
    httpx_mock.add_response(url=URL_B, text=FIXTURE_BODY)

    written, errors = collect_texts(
        [("2024-06765", URL_A), ("2024-06762", URL_B)], tmp_path, delay_s=0
    )

    assert errors == [("2024-06765", 404)]
    assert [p.name for p in written] == ["2024-06762.txt"]
    assert not (tmp_path / "2024-06765.txt").exists()
