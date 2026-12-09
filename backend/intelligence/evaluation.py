"""Honest model evaluation metrics for candidate ranking and binary pair matching."""
from __future__ import annotations


def evaluate_ranking_metrics(
    y_true: list[int],
    y_score: list[float],
    query_groups: list[int | str] | None = None,
    threshold: float = 0.5,
) -> dict:
    """Compute binary classification and ranking metrics from true labels and predicted scores."""
    import numpy as np
    from sklearn.metrics import accuracy_score, average_precision_score, brier_score_loss, f1_score, roc_auc_score

    if not y_true or len(y_true) != len(y_score):
        raise ValueError("y_true and y_score must be non-empty and of equal length")
    yt = np.asarray(y_true, dtype=int)
    ys = np.asarray(y_score, dtype=float)
    yp = (ys >= threshold).astype(int)

    has_both_classes = len(set(yt.tolist())) == 2
    metrics = {
        "n_samples": int(len(yt)),
        "positives": int(yt.sum()),
        "negatives": int((1 - yt).sum()),
        "accuracy": round(float(accuracy_score(yt, yp)), 4),
        "f1": round(float(f1_score(yt, yp, zero_division=0)), 4),
        "brier_score": round(float(brier_score_loss(yt, np.clip(ys, 0.0, 1.0))), 4),
        "roc_auc": round(float(roc_auc_score(yt, ys)), 4) if has_both_classes else None,
        "pr_auc": round(float(average_precision_score(yt, ys)), 4) if has_both_classes else None,
    }

    if query_groups and len(query_groups) == len(y_true):
        grouped: dict[int | str, list[tuple[float, int]]] = {}
        for g, s, t in zip(query_groups, y_score, y_true):
            grouped.setdefault(g, []).append((s, t))
        rrs: list[float] = []
        r1: list[float] = []
        r5: list[float] = []
        for items in grouped.values():
            ranked = sorted(items, key=lambda x: x[0], reverse=True)
            pos_ranks = [i + 1 for i, (_, label) in enumerate(ranked) if label == 1]
            if pos_ranks:
                first = pos_ranks[0]
                rrs.append(1.0 / first)
                r1.append(1.0 if first == 1 else 0.0)
                r5.append(1.0 if first <= 5 else 0.0)
        if rrs:
            metrics["mrr"] = round(float(sum(rrs) / len(rrs)), 4)
            metrics["recall_at_1"] = round(float(sum(r1) / len(r1)), 4)
            metrics["recall_at_5"] = round(float(sum(r5) / len(r5)), 4)
    return metrics
