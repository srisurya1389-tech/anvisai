"""Training pipelines for the Multimodal Fusion MLP and Lost & Found GNN.

Every trained artifact records explicit dataset provenance (`synthetic_benchmark` vs
`database_outcomes`) and honest validation metrics; synthetic training is never
presented as real-world deployment accuracy.
"""
from __future__ import annotations

import random
from pathlib import Path

from .checkpoints import save_checkpoint_metadata
from .evaluation import evaluate_ranking_metrics
from .features import CATEGORIES
from .gnn import build_gnn_module, build_node_features, normalized_adjacency
from .scoring import COMPONENTS, build_fusion_module


def build_synthetic_benchmark(seed: int = 42, n_queries: int = 80, candidates_per_query: int = 6) -> list[dict]:
    """Generate a reproducible synthetic benchmark of (lost, found) component vectors.

    Each query has 1 positive match and (candidates_per_query - 1) distractors
    including hard negatives with attribute contradictions or missing images.
    """
    rng = random.Random(seed)
    rows: list[dict] = []
    for qid in range(n_queries):
        # Positive sample (same item with noisy observations / occasional missing photo)
        has_img = rng.random() > 0.2
        pos = {
            "query_id": qid,
            "label": 1,
            "features": {
                "visual": round(rng.uniform(0.68, 0.96), 4) if has_img else 0.0,
                "text": round(rng.uniform(0.55, 0.95), 4),
                "category": 1.0 if rng.random() > 0.1 else 0.5,
                "location": rng.choice([1.0, 0.6, 0.5]),
                "time": round(rng.uniform(0.65, 1.0), 4),
                "attributes": round(rng.uniform(0.5, 1.0), 4),
                "graph": round(rng.uniform(0.45, 1.0), 4),
            },
        }
        rows.append(pos)
        for _ in range(candidates_per_query - 1):
            hard_neg = rng.random() < 0.35
            neg = {
                "query_id": qid,
                "label": 0,
                "features": {
                    "visual": round(rng.uniform(0.15, 0.55), 4) if has_img else 0.0,
                    "text": round(rng.uniform(0.20, 0.52) if hard_neg else rng.uniform(0.0, 0.35), 4),
                    "category": rng.choice([0.5, 0.0]) if not hard_neg else 1.0,
                    "location": rng.choice([0.1, 0.2, 0.5]),
                    "time": round(rng.uniform(0.0, 0.6), 4),
                    "attributes": 0.0 if hard_neg else round(rng.uniform(0.0, 0.35), 4),
                    "graph": round(rng.uniform(0.0, 0.45), 4),
                },
            }
            rows.append(neg)
    return rows


def train_fusion_model(
    samples: list[dict],
    output_path: str | Path,
    *,
    provenance: str = "synthetic_benchmark",
    epochs: int = 80,
    lr: float = 0.02,
    seed: int = 42,
) -> dict:
    """Train MultimodalFusionNet, validate on held-out queries, export TorchScript + metadata."""
    import torch
    import torch.nn as nn

    if len(samples) < 20:
        raise ValueError("Need at least 20 samples to train and validate fusion model")

    torch.manual_seed(seed)
    query_ids = sorted({s["query_id"] for s in samples})
    rng = random.Random(seed)
    rng.shuffle(query_ids)
    split = max(1, int(0.8 * len(query_ids)))
    train_q = set(query_ids[:split])
    val_q = set(query_ids[split:]) or set(query_ids[-1:])

    train_rows = [s for s in samples if s["query_id"] in train_q]
    val_rows = [s for s in samples if s["query_id"] in val_q]

    def to_tensors(rows: list[dict]):
        x = torch.tensor([[float(r["features"].get(k, 0.0)) for k in COMPONENTS] for r in rows], dtype=torch.float32)
        y = torch.tensor([[float(r["label"])] for r in rows], dtype=torch.float32)
        return x, y

    x_train, y_train = to_tensors(train_rows)
    x_val, y_val = to_tensors(val_rows)

    model = build_fusion_module(len(COMPONENTS))
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-3)
    loss_fn = nn.BCELoss()

    model.train()
    final_loss = 0.0
    for _ in range(epochs):
        opt.zero_grad()
        pred = model(x_train)
        loss = loss_fn(pred, y_train)
        loss.backward()
        opt.step()
        final_loss = float(loss.item())

    model.eval()
    with torch.no_grad():
        val_scores = model(x_val).reshape(-1).tolist()

    val_metrics = evaluate_ranking_metrics(
        [int(r["label"]) for r in val_rows],
        val_scores,
        [r["query_id"] for r in val_rows],
    )

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"state_dict": model.state_dict(), "in_features": len(COMPONENTS)}, str(out))

    meta = {
        "model_type": "MultimodalFusionNet",
        "features": list(COMPONENTS),
        "provenance": provenance,
        "epochs": epochs,
        "train_samples": len(train_rows),
        "val_samples": len(val_rows),
        "final_train_loss": round(final_loss, 4),
        "validation_metrics": val_metrics,
        "disclaimer": (
            "Validation metrics reflect the training/validation dataset provenance only "
            "and do not guarantee real-world ownership accuracy."
        ),
    }
    save_checkpoint_metadata(out, meta)
    return {"checkpoint_path": str(out), "metadata": meta}


def train_synthetic_gnn(
    output_path: str | Path,
    *,
    epochs: int = 80,
    lr: float = 0.02,
    seed: int = 42,
) -> dict:
    """Train LostFoundGNN on a reproducible synthetic report-location-event graph."""
    import torch
    import torch.nn as nn

    rng = random.Random(seed)
    torch.manual_seed(seed)

    locations = [f"location:{i}" for i in range(1, 6)]
    events = [f"event:{i}" for i in range(1, 11)]
    nodes: list[str] = list(locations) + list(events)
    edges: list[dict] = []
    node_meta: dict[str, dict] = {}
    pos_pairs: list[tuple[str, str]] = []
    neg_pairs: list[tuple[str, str]] = []

    report_id = 1
    for pair_idx in range(30):
        loc = locations[pair_idx % len(locations)]
        ev = events[pair_idx % len(events)]
        cat = CATEGORIES[pair_idx % len(CATEGORIES)]
        lost_k = f"report:{report_id}"
        found_k = f"report:{report_id + 1}"
        report_id += 2
        nodes.extend([lost_k, found_k])
        node_meta[lost_k] = {"report_type": "lost", "category": cat, "has_image": True}
        node_meta[found_k] = {"report_type": "found", "category": cat, "has_image": True}
        edges.append({"src": lost_k, "dst": loc, "relation": "reported_at"})
        edges.append({"src": found_k, "dst": loc, "relation": "reported_at"})
        edges.append({"src": lost_k, "dst": ev, "relation": "occurred_on"})
        edges.append({"src": found_k, "dst": ev, "relation": "occurred_on"})
        pos_pairs.append((lost_k, found_k))

    # Build negative pairs across different locations/categories
    lost_nodes = [n for n, m in node_meta.items() if m["report_type"] == "lost"]
    found_nodes = [n for n, m in node_meta.items() if m["report_type"] == "found"]
    pos_set = set(pos_pairs)
    while len(neg_pairs) < len(pos_pairs):
        ln = rng.choice(lost_nodes)
        fn = rng.choice(found_nodes)
        if (ln, fn) not in pos_set:
            neg_pairs.append((ln, fn))

    idx_map, feats, edge_pairs = build_node_features(nodes, edges, node_meta)
    x = torch.tensor(feats, dtype=torch.float32)
    adj = normalized_adjacency(len(nodes), edge_pairs)

    all_pairs = [(idx_map[u], idx_map[v], 1.0) for u, v in pos_pairs] + [
        (idx_map[u], idx_map[v], 0.0) for u, v in neg_pairs
    ]
    rng.shuffle(all_pairs)
    split = int(0.8 * len(all_pairs))
    tr_pairs = all_pairs[:split]
    va_pairs = all_pairs[split:]

    model = build_gnn_module()
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-3)
    loss_fn = nn.BCELoss()

    tr_src = torch.tensor([p[0] for p in tr_pairs], dtype=torch.long)
    tr_dst = torch.tensor([p[1] for p in tr_pairs], dtype=torch.long)
    tr_y = torch.tensor([p[2] for p in tr_pairs], dtype=torch.float32)

    va_src = torch.tensor([p[0] for p in va_pairs], dtype=torch.long)
    va_dst = torch.tensor([p[1] for p in va_pairs], dtype=torch.long)
    va_y = [int(p[2]) for p in va_pairs]

    model.train()
    final_loss = 0.0
    for _ in range(epochs):
        opt.zero_grad()
        emb = model.encode(x, adj)
        preds = model.score_pairs(emb, tr_src, tr_dst)
        loss = loss_fn(preds, tr_y)
        loss.backward()
        opt.step()
        final_loss = float(loss.item())

    model.eval()
    with torch.no_grad():
        emb = model.encode(x, adj)
        va_scores = model.score_pairs(emb, va_src, va_dst).tolist()

    val_metrics = evaluate_ranking_metrics(va_y, va_scores)

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), str(out))
    meta = {
        "model_type": "LostFoundGNN",
        "provenance": "synthetic_benchmark",
        "epochs": epochs,
        "nodes": len(nodes),
        "edges": len(edges),
        "final_train_loss": round(final_loss, 4),
        "validation_metrics": val_metrics,
        "disclaimer": "Trained on synthetic graph topology for link prediction verification only.",
    }
    save_checkpoint_metadata(out, meta)
    return {"checkpoint_path": str(out), "metadata": meta}
