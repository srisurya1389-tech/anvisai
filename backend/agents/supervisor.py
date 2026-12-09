from __future__ import annotations

from .base import AgentOutput
from .langgraph_workflow import build_claim_supervisor_graph, build_matching_supervisor_graph


def triage_confidence(match_score: float, pass_ratio: float | None, n_contradictions: int) -> float:
    """Heuristic triage priority for staff. Not an accuracy metric, not ownership."""
    if pass_ratio is None:
        base = 0.5 * match_score
    else:
        base = 0.4 * match_score + 0.6 * pass_ratio
    return round(max(0.0, min(1.0, base - 0.15 * n_contradictions)), 4)


class Supervisor:
    """LangGraph-backed Supervisor sequencing matching and claim investigation agents."""

    name = "supervisor"
    mode = "langgraph"

    def run_matching(
        self,
        *,
        lost_view,
        lost_meta: dict,
        candidates: list[dict],
        edges: list[dict],
        node_meta: dict[str, dict],
        weights: dict,
        visual_encoder,
        text_encoder=None,
        fusion=None,
        gnn_engine=None,
    ) -> dict:
        graph = build_matching_supervisor_graph()
        out = graph.invoke({
            "lost_view": lost_view,
            "lost_meta": lost_meta,
            "candidates": candidates,
            "edges": edges,
            "node_meta": node_meta,
            "weights": weights,
            "visual_encoder": visual_encoder,
            "text_encoder": text_encoder,
            "fusion": fusion,
            "gnn_engine": gnn_engine,
            "traces": [],
        })
        return {
            "ranked_results": out.get("ranked_results", []),
            "vision_findings": out.get("vision_findings", {}),
            "description_findings": out.get("description_findings", {}),
            "graph_findings": out.get("graph_findings", {}),
            "traces": out.get("traces", []),
        }

    def open_investigation(
        self,
        *,
        item_text: str,
        claimant_statement: str,
        private_checks: list[dict],
        category: str | None = None,
        lost_text: str | None = None,
        match_components: dict | None = None,
        match_contradictions: list[str] | None = None,
    ) -> AgentOutput:
        graph = build_claim_supervisor_graph()
        out = graph.invoke({
            "phase": "open",
            "item_text": item_text,
            "claimant_statement": claimant_statement,
            "private_checks": private_checks,
            "category": category,
            "lost_text": lost_text,
            "match_components": match_components,
            "match_contradictions": match_contradictions or [],
        })
        return AgentOutput(out["investigation_data"], out["traces"])

    def evaluate(
        self,
        *,
        checks: list[dict],
        answers: dict[int, str],
        secret: str,
        contradictions: list[str],
        match_score: float,
        claimant_id: int,
        finder_id: int,
        prior_claims_same_item: int,
        claims_last_24h: int,
        competing_claims_same_item: int = 0,
    ) -> dict:
        graph = build_claim_supervisor_graph()
        out = graph.invoke({
            "phase": "evaluate",
            "checks": checks,
            "answers": answers,
            "secret": secret,
            "contradictions": contradictions,
            "match_score": match_score,
            "claimant_id": claimant_id,
            "finder_id": finder_id,
            "prior_claims_same_item": prior_claims_same_item,
            "competing_claims_same_item": competing_claims_same_item,
            "claims_last_24h": claims_last_24h,
        })
        return {
            "verification": out["verification_data"],
            "critic": out["critic_data"],
            "triage_confidence": out["triage_confidence"],
            "next_status": out["next_status"],
            "traces": out["traces"],
        }
