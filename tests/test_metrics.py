from first_principles_ai.metrics import precision_at_k, recall_at_k, reciprocal_rank, mean_reciprocal_rank

def test_retrieval_metrics():
    gold, ranked={'d1','d3'},['d2','d3','d1']
    assert precision_at_k(gold,ranked,2)==0.5
    assert recall_at_k(gold,ranked,2)==0.5
    assert reciprocal_rank(gold,ranked)==0.5
    assert mean_reciprocal_rank([(gold,ranked)])==0.5
