from lobbylist.link.pool import pool_candidates, stratified_sample

ITEMS = [(f"a{i}", i) for i in range(100)]  # (activity_id, token_count)


def test_stratified_sample_is_deterministic_and_covers_strata():
    first = stratified_sample(ITEMS, per_stratum=4, n_strata=5, seed=7)
    second = stratified_sample(ITEMS, per_stratum=4, n_strata=5, seed=7)

    assert first == second
    assert len(first) == 20
    assert len(set(first)) == 20
    # each quintile of the length-sorted population contributes exactly 4
    for stratum in range(5):
        stratum_ids = {f"a{i}" for i in range(stratum * 20, (stratum + 1) * 20)}
        assert len(stratum_ids & set(first)) == 4


def test_different_seeds_differ():
    assert stratified_sample(ITEMS, 4, 5, seed=1) != stratified_sample(ITEMS, 4, 5, seed=2)


def test_pool_unions_rankers_with_provenance():
    rankings = {
        "bm25": {"act1": ["d1", "d2", "d3"]},
        "tfidf": {"act1": ["d2", "d4", "d5"]},
    }

    pool = pool_candidates(rankings, depth=2)

    assert pool == {"act1": {"d1": ["bm25#1"], "d2": ["bm25#2", "tfidf#1"], "d4": ["tfidf#2"]}}
