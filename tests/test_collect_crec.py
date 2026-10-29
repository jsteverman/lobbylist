from pathlib import Path

from lobbylist.collect.crec import collect_mods

FIXTURE = (Path(__file__).parent / "fixtures" / "crec" / "mods-2024-01-10-trimmed.xml").read_text()

URL_SESSION = "https://www.govinfo.gov/metadata/pkg/CREC-2024-01-10/mods.xml"
URL_HOLIDAY = "https://www.govinfo.gov/metadata/pkg/CREC-2024-01-01/mods.xml"


def test_writes_session_days_and_skips_non_session_days(tmp_path, httpx_mock):
    httpx_mock.add_response(url=URL_SESSION, text=FIXTURE)
    httpx_mock.add_response(url=URL_HOLIDAY, status_code=302, headers={"Location": "https://www.govinfo.gov/error"})

    written, skipped = collect_mods(["2024-01-10", "2024-01-01"], tmp_path, delay_s=0)

    assert [p.name for p in written] == ["CREC-2024-01-10.xml"]
    assert written[0].read_text() == FIXTURE
    assert skipped == ["2024-01-01"]


def test_resumes_by_skipping_existing_files(tmp_path, httpx_mock):
    (tmp_path / "CREC-2024-01-10.xml").write_text("already here")

    written, skipped = collect_mods(["2024-01-10"], tmp_path, delay_s=0)

    assert written == [] and skipped == []
    assert httpx_mock.get_requests() == []
