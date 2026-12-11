def query_metrics(QR: int, confirmed: int):
    if not 0 <= confirmed <= QR:
        raise ValueError("Invalid relabelling query counts")
    return dict(
        trusted_relabelling_queries=QR,
        confirmed_noisy_labels=confirmed,
        noisy_labels_per_query=confirmed / QR if QR else 0.0,
    )
