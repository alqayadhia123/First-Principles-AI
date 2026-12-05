def precision_at_k(relevant, ranked, k):
    if k <= 0: raise ValueError('k must be positive')
    return sum(x in relevant for x in ranked[:k]) / k

def recall_at_k(relevant, ranked, k):
    if k <= 0: raise ValueError('k must be positive')
    return sum(x in relevant for x in ranked[:k]) / len(relevant) if relevant else 0.0

def reciprocal_rank(relevant, ranked):
    for rank, item in enumerate(ranked, 1):
        if item in relevant: return 1.0 / rank
    return 0.0

def mean_reciprocal_rank(rows):
    return sum(reciprocal_rank(g, r) for g, r in rows) / len(rows) if rows else 0.0
