import pytest
from fastapi.testclient import TestClient

from lobbylist.index import fts
from lobbylist.serve.app import create_app


@pytest.fixture
def client(fixture_db, tmp_path):
    fixture_db.execute("INSERT INTO crec_granules (granule_id, package_id, congress, granule_class, granule_date, title)"
                       " VALUES ('CREC-X-PgH9', 'CREC-X', 118, 'HOUSE', '2024-02-01', 'DEBATE ON H.R. 5045')")
    fixture_db.execute("INSERT INTO crec_texts VALUES ('CREC-X-PgH9', 'Debate concerning H.R. 5045, conservation')")
    fixture_db.execute("INSERT INTO activity_bills VALUES"
                       " ('295a9fd5-5775-4a38-b8d3-8897973ab6cd:0', 118, 'hr5045')")
    fixture_db.execute("INSERT INTO bill_granules VALUES (118, 'hr5045', 'CREC-X-PgH9')")
    fixture_db.execute("INSERT INTO links VALUES"
                       " ('7866327b-c892-4430-b9f0-1f0f679c58c6:0', 'fr_doc', '2024-06765',"
                       "  'suggested:bm25-fulltext', 4.2, 1)")
    fts.build(fixture_db)
    fixture_db.commit()
    # fixture_db was opened on tmp_path/fixture.sqlite by conftest
    return TestClient(create_app(tmp_path / "fixture.sqlite"))


def test_home_shows_corpus_stats(client):
    body = client.get("/").text
    assert "LobbyList" in body and "activities" in body


def test_db_path_env_var_overrides_default(fixture_db, tmp_path, monkeypatch):
    monkeypatch.setenv("LOBBYLIST_DB", str(tmp_path / "fixture.sqlite"))
    fts.build(fixture_db)
    fixture_db.commit()

    body = TestClient(create_app()).get("/").text

    assert "LobbyList" in body


def test_search_finds_activities_and_names(client):
    body = client.get("/search", params={"q": "emergency disaster preparedness"}).text
    assert "E-COM 9-1-1 DISPATCH CENTER" in body

    body = client.get("/search", params={"q": "garson"}).text
    assert "/lobbyist/38841" in body


def test_activity_page_shows_meta_lobbyists_and_cited_links(client):
    body = client.get("/activity/295a9fd5-5775-4a38-b8d3-8897973ab6cd:0").text
    assert "CHESAPEAKE CONSERVANCY" in body
    assert "Support enactment of HR 5045" in body
    assert "DEBATE ON H.R. 5045" in body
    assert "HR5045" in body and "118th Congress" in body


def test_document_page_shows_reverse_suggested_links(client):
    body = client.get("/document/2024-06765").text
    assert "Foreign Endangered Species" in body
    assert "E-COM 9-1-1 DISPATCH CENTER" in body  # the suggested activity's client


def test_granule_page_shows_reverse_cited_links(client):
    body = client.get("/granule/CREC-X-PgH9").text
    assert "CHESAPEAKE CONSERVANCY" in body


def test_lobbyist_and_client_pages(client):
    assert "GARSON" in client.get("/lobbyist/38841").text
    assert "Non profit conservation" in client.get("/client/58117").text
