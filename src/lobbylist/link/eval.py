"""Score a ranker against gold activity → document pairs."""

from collections.abc import Callable, Iterable


def score(
    gold_by_activity: dict[str, set[str]],
    rank: Callable[[str], Iterable[str]],
    ks: tuple[int, ...] = (1, 10, 100),
) -> dict[str, float]:
    recalls: dict[int, list[float]] = {k: [] for k in ks}
    successes: dict[int, list[float]] = {k: [] for k in ks}
    reciprocal_ranks: list[float] = []
    for activity_id, gold in gold_by_activity.items():
        ranking = list(rank(activity_id) or [])
        for k in ks:
            hits = gold & set(ranking[:k])
            recalls[k].append(len(hits) / len(gold))
            successes[k].append(1.0 if hits else 0.0)
        reciprocal_ranks.append(_reciprocal_rank(ranking, gold))
    return _aggregate(recalls, successes, reciprocal_ranks)


def _reciprocal_rank(ranking: list[str], gold: set[str]) -> float:
    for position, document in enumerate(ranking, start=1):
        if document in gold:
            return 1 / position
    return 0.0


def _aggregate(
    recalls: dict[int, list[float]],
    successes: dict[int, list[float]],
    reciprocal_ranks: list[float],
) -> dict[str, float]:
    n = len(reciprocal_ranks)
    result: dict[str, float] = {f"recall@{k}": sum(values) / n for k, values in recalls.items()}
    for k, values in successes.items():
        result[f"success@{k}"] = sum(values) / n
    result["mrr"] = sum(reciprocal_ranks) / n
    result["n_activities"] = n
    return result
