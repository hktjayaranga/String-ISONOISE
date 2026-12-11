"""Set metrics; zero denominators explicitly reported as 0.0."""


def precision_recall_f1(predicted_set, true_set):
    predicted, truth = set(predicted_set), set(true_set)
    tp = len(predicted & truth)
    precision = tp / len(predicted) if predicted else 0.0
    recall = tp / len(truth) if truth else 0.0
    return dict(
        precision=precision,
        recall=recall,
        f1=2 * precision * recall / (precision + recall) if precision + recall else 0.0,
        tp=tp,
        fp=len(predicted - truth),
        fn=len(truth - predicted),
        support=len(truth),
    )


def precision_at_k(ranking, true_set, k):
    if k <= 0:
        raise ValueError("k must be positive")
    prefix = list(ranking)[:k]
    return sum(x in true_set for x in prefix) / len(prefix) if prefix else 0.0


def predicted_noisy_set(result, semantics):
    if semantics == "confirmed_corrections":
        return {c.input for c in result.C}
    if semantics == "first_suspicious":
        return set(result.trace[0].suspicious) if result.trace else set()
    if semantics == "union_suspicious":
        return {x for trace in result.trace for x in trace.suspicious}
    raise ValueError(
        "Explicit predicted_set required: confirmed_corrections, first_suspicious, union_suspicious"
    )
