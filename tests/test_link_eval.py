from lobbylist.link.eval import score


def test_scores_recall_at_k_and_mrr():
    gold = {"a": {"d1"}, "b": {"d2", "d3"}}
    rankings = {"a": ["d1", "x"], "b": ["x", "d2", "y"]}

    result = score(gold, rankings.get, ks=(1, 2))

    assert result["recall@1"] == 0.5  # a: 1/1, b: 0/2
    assert result["recall@2"] == 0.75  # a: 1/1, b: 1/2
    assert result["success@1"] == 0.5  # a found one, b found none
    assert result["success@2"] == 1.0  # both found at least one
    assert result["mrr"] == 0.75  # a: 1/1, b: 1/2
    assert result["n_activities"] == 2


def test_activity_with_no_ranking_scores_zero():
    result = score({"a": {"d1"}}, lambda _: [], ks=(1,))

    assert result["recall@1"] == 0.0
    assert result["mrr"] == 0.0
