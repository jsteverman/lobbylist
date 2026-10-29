import numpy as np

from lobbylist.link import dense


def test_query_prefix_applied_only_to_queries():
    texts = ["cross-border trade"]

    queries = dense.prefixed(texts, "query", "BAAI/bge-small-en-v1.5")
    documents = dense.prefixed(texts, "document", "BAAI/bge-small-en-v1.5")

    assert queries[0].startswith("Represent this sentence")
    assert documents == texts


def test_unknown_model_gets_no_prefix():
    assert dense.prefixed(["x"], "query", "some/other-model") == ["x"]


def test_cosine_ranks_by_direction_not_magnitude():
    documents = np.array([[10.0, 0.0], [0.0, 0.1]])
    queries = np.array([[0.0, 3.0]])

    scores = dense.cosine_scores(queries, documents)

    assert scores.shape == (1, 2)
    assert scores[0][1] > scores[0][0]
    np.testing.assert_allclose(scores[0][1], 1.0, atol=1e-6)
