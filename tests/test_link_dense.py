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


def test_chunk_text_short_text_is_one_chunk():
    assert dense.chunk_text("a short disclosure") == ["a short disclosure"]
    assert dense.chunk_text("") == [""]
    assert dense.chunk_text(None) == [""]


def test_chunk_text_overlaps_and_covers_the_tail():
    words = [f"w{i}" for i in range(500)]

    chunks = dense.chunk_text(" ".join(words), max_words=200, overlap=40)

    assert len(chunks) == 3
    assert chunks[0].split()[0] == "w0"
    assert chunks[1].split()[0] == "w160"  # step = max_words - overlap
    assert chunks[-1].split()[-1] == "w499"  # tail never lost


def test_chunk_corpus_tracks_owners():
    long_text = " ".join(["word"] * 500)

    chunks, owners = dense.chunk_corpus(["short one", long_text, "short two"], max_words=200, overlap=40)

    assert len(chunks) == 5
    assert list(owners) == [0, 1, 1, 1, 2]


def test_chunked_scores_pool_max_over_document_chunks():
    # doc A has two chunks (one on-topic), doc B has one off-topic chunk
    doc_vectors = np.array([[1.0, 0.0], [0.0, 1.0], [-1.0, 0.0]])
    doc_starts = np.array([0, 2])  # A = rows 0-1, B = row 2
    query_vectors = np.array([[0.0, 2.0]])

    scores = dense.chunked_cosine_scores(query_vectors, doc_vectors, doc_starts)

    assert scores.shape == (1, 2)
    np.testing.assert_allclose(scores[0], [1.0, 0.0], atol=1e-6)  # A scored by its best chunk


def test_cosine_ranks_by_direction_not_magnitude():
    documents = np.array([[10.0, 0.0], [0.0, 0.1]])
    queries = np.array([[0.0, 3.0]])

    scores = dense.cosine_scores(queries, documents)

    assert scores.shape == (1, 2)
    assert scores[0][1] > scores[0][0]
    np.testing.assert_allclose(scores[0][1], 1.0, atol=1e-6)
