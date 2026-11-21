import numpy as np

from lobbylist.link.fuse import rrf_top


def test_agreement_beats_single_ranker_enthusiasm():
    # doc0 is top in both rankers; doc1 is #1 in A but bottom in B
    scores_a = np.array([[0.8, 0.9, 0.1, 0.0]])
    scores_b = np.array([[0.7, 0.0, 0.6, 0.1]])

    (top,), (fused,) = rrf_top([scores_a, scores_b], depth=3)

    assert top[0] == 0
    assert list(fused) == sorted(fused, reverse=True)


def test_item_outside_both_pools_is_excluded():
    scores_a = np.array([[5.0, 4.0, 3.0, 0.0]])
    scores_b = np.array([[5.0, 4.0, 3.0, 0.0]])

    (top,), _ = rrf_top([scores_a, scores_b], depth=4, pool=3)

    assert 3 not in top


def test_depth_caps_results_and_rows_stay_aligned():
    scores = np.random.default_rng(7).random((3, 20))

    tops, fused = rrf_top([scores, scores], depth=5)

    assert len(tops) == 3
    assert all(len(t) == 5 and len(f) == 5 for t, f in zip(tops, fused))
    # identical rankers: fused order equals each ranker's own order
    assert list(tops[0]) == list(np.argsort(-scores[0])[:5])
