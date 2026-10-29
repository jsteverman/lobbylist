from lobbylist.index import fts


def test_bm25_ranks_the_on_topic_document_first(fixture_db):
    fts.build(fixture_db)

    results = fts.search_documents(fixture_db, "endangered species permit applications")

    assert results[0][0] == "2024-06765"


def test_finds_activities_from_free_text(fixture_db):
    fts.build(fixture_db)

    ids = [r[0] for r in fts.search_activities(fixture_db, "emergency disaster preparedness funding")]

    assert "7866327b-c892-4430-b9f0-1f0f679c58c6:0" in ids


def test_punctuation_heavy_queries_do_not_break_fts_syntax(fixture_db):
    fts.build(fixture_db)

    results = fts.search_documents(
        fixture_db, 'Support enactment of H.R. 5045, S.2620 ("the Act") -- see RIN 1235-AA43.'
    )

    assert isinstance(results, list)


def test_empty_query_returns_nothing(fixture_db):
    fts.build(fixture_db)

    assert fts.search_documents(fixture_db, " ... ") == []
