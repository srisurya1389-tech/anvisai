"""PyTorch Graph Neural Network (2-layer GraphSAGE-style message passing) for Lost & Found graphs.

Nodes represent reports (`report:<id>`), locations (`location:<id>`), and day-location
events (`event:<id>`). The GNN learns structural embeddings over the heterogeneous graph
and scores candidate links (`lost_report <-> found_report`). If no trained GNN checkpoint
is loaded, deterministic structural graph overlap is returned and explicitly labelled.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from .features import CATEGORIES

NODE_FEATURE_DIM = 3 + 2 + len(CATEGORIES) + 2  # type(3) + report_kind(2) + category(11) + degree/recency(2) = 18


def _category_vec(category: str | None) -> list[float]:
    vec = [0.0] * len(CATEGORIES)
    if category in CATEGORIES:
        vec[CATEGORIES.index(category)] = 1.0
    return vec


def build_node_features(
    nodes: list[str],
    edges: list[dict],
    node_meta: dict[str, dict] | None = None,
) -> tuple[dict[str, int], list[list[float]], list[tuple[int, int]]]:
    """Build node index map, dense feature vectors, and undirected edge index list."""
    meta = node_meta or {}
    idx_map = {n: i for i, n in enumerate(nodes)}
    deg = [0] * len(nodes)
    edge_pairs: list[tuple[int, int]] = []
    for e in edges:
        s, d = e.get("src", ""), e.get("dst", "")
        if s in idx_map and d in idx_map:
            si, di = idx_map[s], idx_map[d]
            edge_pairs.append((si, di))
            edge_pairs.append((di, si))
            deg[si] += 1
            deg[di] += 1

    max_deg = max(1, max(deg, default=1))
    feats: list[list[float]] = []
    for i, node in enumerate(nodes):
        info = meta.get(node, {})
        kind_prefix = node.split(":", 1)[0]
        type_oh = [
            1.0 if kind_prefix == "report" else 0.0,
            1.0 if kind_prefix == "location" else 0.0,
            1.0 if kind_prefix == "event" else 0.0,
        ]
        rtype = info.get("report_type")
        rk_oh = [1.0 if rtype == "lost" else 0.0, 1.0 if rtype == "found" else 0.0]
        cat_oh = _category_vec(info.get("category"))
        deg_norm = deg[i] / max_deg
        has_img = 1.0 if info.get("has_image") else 0.0
        feats.append(type_oh + rk_oh + cat_oh + [deg_norm, has_img])
    return idx_map, feats, edge_pairs


def build_gnn_module(in_dim: int = NODE_FEATURE_DIM, hidden_dim: int = 32, emb_dim: int = 16):
    import torch
    import torch.nn as nn
    import torch.nn.functional as F

    class LostFoundGNN(nn.Module):
        def __init__(self):
            super().__init__()
            self.self_1 = nn.Linear(in_dim, hidden_dim)
            self.neigh_1 = nn.Linear(in_dim, hidden_dim)
            self.self_2 = nn.Linear(hidden_dim, emb_dim)
            self.neigh_2 = nn.Linear(hidden_dim, emb_dim)
            self.link_mlp = nn.Sequential(
                nn.Linear(emb_dim * 4, 32),
                nn.ReLU(),
                nn.Linear(32, 1),
            )

        def encode(self, x: torch.Tensor, adj_norm: torch.Tensor) -> torch.Tensor:
            h1 = F.relu(self.self_1(x) + self.neigh_1(adj_norm @ x))
            h2 = self.self_2(h1) + self.neigh_2(adj_norm @ h1)
            return F.normalize(h2, p=2, dim=-1)

        def score_pairs(self, emb: torch.Tensor, src_idx: torch.Tensor, dst_idx: torch.Tensor) -> torch.Tensor:
            hu = emb[src_idx]
            hv = emb[dst_idx]
            pair = torch.cat([hu, hv, torch.abs(hu - hv), hu * hv], dim=-1)
            return torch.sigmoid(self.link_mlp(pair)).squeeze(-1)

    return LostFoundGNN()


def normalized_adjacency(num_nodes: int, edge_pairs: list[tuple[int, int]]):
    import torch

    adj = torch.zeros((num_nodes, num_nodes), dtype=torch.float32)
    for u, v in edge_pairs:
        adj[u, v] = 1.0
    row_sum = adj.sum(dim=1, keepdim=True).clamp(min=1.0)
    return adj / row_sum


@dataclass
class GNNInferenceEngine:
    model: object | None
    name: str
    is_model: bool

    def score_graph(
        self,
        lost_key: str,
        found_key: str,
        edges: list[dict],
        node_meta: dict[str, dict] | None = None,
    ) -> dict:
        # Collect deterministic structural counts first (always useful for explanation)
        touching_lost = [e for e in edges if lost_key in (e["src"], e["dst"])]
        touching_found = [e for e in edges if found_key in (e["src"], e["dst"])]
        lost_locs = {e["dst"] if e["src"] == lost_key else e["src"]
                     for e in touching_lost if e.get("relation") == "reported_at"}
        found_locs = {e["dst"] if e["src"] == found_key else e["src"]
                      for e in touching_found if e.get("relation") == "reported_at"}
        lost_events = {e["dst"] if e["src"] == lost_key else e["src"]
                       for e in touching_lost if e.get("relation") == "occurred_on"}
        found_events = {e["dst"] if e["src"] == found_key else e["src"]
                        for e in touching_found if e.get("relation") == "occurred_on"}
        shared_locs = len(lost_locs & found_locs)
        shared_events = len(lost_events & found_events)

        if self.model is not None and edges:
            import torch

            nodes_set = {lost_key, found_key}
            for e in edges:
                nodes_set.add(e["src"])
                nodes_set.add(e["dst"])
            nodes = sorted(nodes_set)
            # Exclude direct candidate_for edge between lost_key and found_key during inference to avoid leakage
            filtered_edges = [
                e for e in edges
                if not (
                    e.get("relation") == "candidate_for"
                    and {e["src"], e["dst"]} == {lost_key, found_key}
                )
            ]
            idx_map, feats, pairs = build_node_features(nodes, filtered_edges, node_meta)
            x = torch.tensor(feats, dtype=torch.float32)
            adj = normalized_adjacency(len(nodes), pairs)
            with torch.no_grad():
                emb = self.model.encode(x, adj)
                prob = self.model.score_pairs(
                    emb,
                    torch.tensor([idx_map[lost_key]], dtype=torch.long),
                    torch.tensor([idx_map[found_key]], dtype=torch.long),
                )[0].item()
            score = round(float(max(0.0, min(1.0, prob))), 4)
        else:
            # Transparent heuristic graph structural score when no trained GNN checkpoint is loaded
            score = round(min(1.0, 0.55 * (1.0 if shared_locs else 0.0) + 0.45 * (1.0 if shared_events else 0.0)), 4)

        return {
            "graph_score": score,
            "shared_locations": shared_locs,
            "shared_events": shared_events,
            "lost_degree": len(touching_lost),
            "found_degree": len(touching_found),
            "model": self.name,
            "is_model": self.is_model,
        }


def load_gnn_engine(path: str = "") -> tuple[GNNInferenceEngine, dict]:
    if path and os.path.exists(path):
        try:
            import torch

            model = build_gnn_module()
            state = torch.load(path, map_location="cpu", weights_only=True)
            model.load_state_dict(state)
            model.eval()
            name = f"gnn:{os.path.basename(path)}"
            return GNNInferenceEngine(model=model, name=name, is_model=True), {
                "mode": "model", "name": name, "reason": "loaded",
            }
        except Exception as exc:
            reason = f"gnn checkpoint failed to load, using heuristic: {type(exc).__name__}"
    else:
        reason = "no trained GNN checkpoint configured (GNN_MODEL_PATH empty or missing)"
    return GNNInferenceEngine(model=None, name="heuristic-graph-overlap", is_model=False), {
        "mode": "fallback", "name": "heuristic-graph-overlap", "reason": reason,
    }
