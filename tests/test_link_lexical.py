import math

import numpy as np

from lobbylist.link import lexical


def _counts(texts, extra_corpora=()):
    token_lists = [lexical.tokenize(t) for t in texts]
    corpora = [token_lists, *([lexical.tokenize(t) for t in c] for c in extra_corpora)]
    vocab = lexical.build_vocabulary(corpora)
    return lexical.count_matrix(token_lists, vocab), vocab


def test_tokenize_lowercases_and_keeps_alphanumerics():
    assert lexical.tokenize('H.R. 5045, S.2620 ("the Act")') == ["h", "r", "5045", "s", "2620", "the", "act"]


def test_tfidf_matches_hand_computation():
    counts, vocab = _counts(["a a b", "b c"])
    df = lexical.document_frequency(counts)

    weights = lexical.tfidf_weights(counts, df, n_docs=2).toarray()

    ln2 = math.log(2)
    assert weights[0][vocab["a"]] == 2 * ln2  # tf=2, df=1
    assert weights[0][vocab["b"]] == 0.0  # df=N -> idf 0
    assert weights[1][vocab["c"]] == ln2


def test_cosine_of_identical_documents_is_one():
    counts, _ = _counts(["permit endangered species", "marine mammals"])
    df = lexical.document_frequency(counts)
    weights = lexical.tfidf_weights(counts, df, n_docs=2)

    scores = lexical.cosine_scores(weights, weights)

    np.testing.assert_allclose(np.diag(scores), 1.0)


def test_bm25_weights_saturate_term_frequency():
    counts, vocab = _counts(["x", "x x x x x x x x x x"])
    df = lexical.document_frequency(counts)

    weights = lexical.bm25_weights(counts, df, n_docs=2).toarray()

    once, ten_times = weights[0][vocab["x"]], weights[1][vocab["x"]]
    assert once < ten_times < 10 * once


def test_all_three_rankers_prefer_the_on_topic_document():
    doc_texts = ["endangered species permit applications fish wildlife", "marine mammals bridge restoration richmond"]
    query_texts = ["comments on the permit for endangered species"]
    doc_tokens = [lexical.tokenize(t) for t in doc_texts]
    query_tokens = [lexical.tokenize(t) for t in query_texts]
    vocab = lexical.build_vocabulary([doc_tokens, query_tokens])
    docs = lexical.count_matrix(doc_tokens, vocab)
    queries = lexical.count_matrix(query_tokens, vocab)
    df = lexical.document_frequency(docs, queries)
    n = docs.shape[0] + queries.shape[0]

    tfidf = lexical.cosine_scores(lexical.tfidf_weights(queries, df, n), lexical.tfidf_weights(docs, df, n))
    bm25cos = lexical.cosine_scores(lexical.bm25_weights(queries, df, n), lexical.bm25_weights(docs, df, n))
    bm25 = lexical.bm25_scores(queries, docs, df, n)

    for scores in (tfidf, bm25cos, bm25):
        assert scores[0][0] > scores[0][1]
