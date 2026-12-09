from __future__ import annotations

from intelligence.gnn import GNNInferenceEngine

from .base import AgentOutput, Trace


class GraphAgent:
    """Graph intelligence agent combining structural counts and optional GNN link prediction."""

    name = "graph"

    def run(
        self,
        report_key: str,
        edges: list[dict],
        *,
        candidate_key: str | None = None,
        gnn_engine: GNNInferenceEngine | None = None,
        node_meta: dict[str, dict] | None = None,
    ) -> AgentOutput:
        """edges: [{"src": "report:1", "dst": "location:2", "relation": "reported_at"}, ...]"""
        touching = [e for e in edges if report_key in (e["src"], e["dst"])]
        neighbours = {e["dst"] if e["src"] == report_key else e["src"] for e in touching}
        shared_location = set()
        for e in touching:
            if e["relation"] == "reported_at":
                loc = e["dst"] if e["src"] == report_key else e["src"]
                shared_location |= {
                    x["src"]
                    for x in edges
                    if x["dst"] == loc and x["relation"] == "reported_at" and x["src"] != report_key
                }

        graph_score = 0.0
        model_label = "heuristic graph features (no trained GNN)"
        shared_locs = 0
        shared_events = 0
        if candidate_key is not None and gnn_engine is not None:
            g = gnn_engine.score_graph(report_key, candidate_key, edges, node_meta)
            graph_score = g["graph_score"]
            shared_locs = g["shared_locations"]
            shared_events = g["shared_events"]
            model_label = g["model"]

        data = {
            "degree": len(neighbours),
            "co_located_reports": len(shared_location),
            "candidate_links": sum(1 for e in touching if e["relation"] == "candidate_for"),
            "shared_locations": shared_locs,
            "shared_events": shared_events,
            "graph_score": graph_score,
            "model": model_label,
        }
        return AgentOutput(data, [Trace(self.name, "computed graph features", data, "admin")])
