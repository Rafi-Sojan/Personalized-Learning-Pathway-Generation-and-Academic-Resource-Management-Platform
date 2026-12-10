def hit_rate(recommended: list[str], relevant: set[str], k: int = 5) -> float:
    """Return one when any relevant item appears in the first k recommendations."""
    return float(bool(set(recommended[:max(0, k)]) & relevant))


def ndcg(recommended: list[str], relevant: set[str], k: int = 5) -> float:
    """Compute binary-relevance normalized discounted cumulative gain at k."""
    import math

    remaining = relevant.copy()
    dcg = 0.0
    for index, item in enumerate(recommended[:max(0, k)]):
        if item in remaining:
            dcg += 1.0 / math.log2(index + 2)
            remaining.remove(item)
    ideal_hits = min(len(relevant), k)
    ideal_dcg = sum(1.0 / math.log2(index + 2) for index in range(ideal_hits))
    return dcg / ideal_dcg if ideal_dcg else 0.0
