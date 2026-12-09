"""LangGraph Supervisor workflows connecting all ANVIS AI agents end-to-end.

Two compiled LangGraph StateGraphs:
1. MatchingSupervisorGraph:
   vision_analysis -> description_analysis -> location_time_analysis ->
   graph_intelligence -> multimodal_matching -> final_ranking
2. ClaimSupervisorGraph:
   Conditional router by `phase`:
   - "open"     -> investigation_node -> END
   - "evaluate" -> verification_node -> critic_node -> supervisor_route -> END

No AI node ever approves ownership; final claim decisions remain human-only.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from .base import Trace
from .critic import CriticAgent
from .description import DescriptionAgent
from .graph import GraphAgent
from .investigation import InvestigationAgent
from .location_time import LocationTimeAgent
from .matching import MatchingAgent
from .verification import VerificationAgent
from .vision import VisionAgent


class MatchingState(TypedDict, total=False):
    lost_view: Any
    lost_meta: dict
    candidates: list[dict]  # each: {"found_view": ItemView, "found_meta": dict}
    edges: list[dict]
    node_meta: dict[str, dict]
    weights: dict
    visual_encoder: Any
    text_encoder: Any
    fusion: Any
    gnn_engine: Any
    vision_findings: dict[int, dict]
    description_findings: dict[int, dict]
    location_time_findings: dict[int, dict]
    graph_findings: dict[int, dict]
    scored_results: list[dict]
    ranked_results: list[dict]
    traces: list[Trace]


def _vision_node(state: MatchingState) -> MatchingState:
    agent = VisionAgent()
    traces = list(state.get("traces", []))
    findings: dict[int, dict] = {}
    lost_view = state["lost_view"]
    lost_sigs = lost_view.all_visuals()
    lost_out = agent.run(lost_sigs)
    findings[lost_view.report_id] = lost_out.data
    traces.extend(lost_out.traces)
    for cand in state["candidates"]:
        fv = cand["found_view"]
        fsigs = fv.all_visuals()
        out = agent.run(fsigs)
        findings[fv.report_id] = out.data
        traces.extend(out.traces)
    return {"vision_findings": findings, "traces": traces}


def _description_node(state: MatchingState) -> MatchingState:
    agent = DescriptionAgent()
    traces = list(state.get("traces", []))
    findings: dict[int, dict] = {}
    lost_view = state["lost_view"]
    lost_out = agent.run(lost_view.text, is_public=False)
    findings[lost_view.report_id] = lost_out.data
    traces.extend(lost_out.traces)
    for cand in state["candidates"]:
        fv = cand["found_view"]
        out = agent.run(fv.text, is_public=True)
        findings[fv.report_id] = out.data
        traces.extend(out.traces)
    return {"description_findings": findings, "traces": traces}


def _location_time_node(state: MatchingState) -> MatchingState:
    agent = LocationTimeAgent()
    traces = list(state.get("traces", []))
    findings: dict[int, dict] = {}
    lost_meta = state["lost_meta"]
    for cand in state["candidates"]:
        fv = cand["found_view"]
        out = agent.run(lost_meta, cand["found_meta"])
        findings[fv.report_id] = out.data
        traces.extend(out.traces)
    return {"location_time_findings": findings, "traces": traces}


def _graph_node(state: MatchingState) -> MatchingState:
    agent = GraphAgent()
    traces = list(state.get("traces", []))
    findings: dict[int, dict] = {}
    lost_id = state["lost_view"].report_id
    lost_key = f"report:{lost_id}"
    edges = state.get("edges", [])
    gnn_engine = state.get("gnn_engine")
    node_meta = state.get("node_meta")
    for cand in state["candidates"]:
        fv = cand["found_view"]
        found_key = f"report:{fv.report_id}"
        out = agent.run(
            lost_key,
            edges,
            candidate_key=found_key,
            gnn_engine=gnn_engine,
            node_meta=node_meta,
        )
        findings[fv.report_id] = out.data
        traces.extend(out.traces)
    return {"graph_findings": findings, "traces": traces}


def _matching_node(state: MatchingState) -> MatchingState:
    agent = MatchingAgent()
    traces = list(state.get("traces", []))
    lost_view = state["lost_view"]
    graph_findings = state.get("graph_findings", {})
    scored: list[dict] = []
    for cand in state["candidates"]:
        fv = cand["found_view"]
        gf = graph_findings.get(fv.report_id, {})
        out = agent.run(
            lost_view,
            fv,
            state["weights"],
            state["visual_encoder"],
            fusion=state.get("fusion"),
            text_encoder=state.get("text_encoder"),
            graph_score=gf.get("graph_score", 0.0),
            graph_source=gf.get("model", "heuristic-graph-overlap"),
        )
        scored.append({"found_report_id": fv.report_id, "result": out.data, "traces": out.traces})
        traces.extend(out.traces)
    return {"scored_results": scored, "traces": traces}


def _ranking_node(state: MatchingState) -> MatchingState:
    traces = list(state.get("traces", []))
    scored = list(state.get("scored_results", []))
    scored.sort(key=lambda item: item["result"].score, reverse=True)
    traces.append(
        Trace(
            "supervisor",
            "langgraph matching pipeline completed",
            {"candidates_ranked": len(scored), "top_score": scored[0]["result"].score if scored else 0.0},
            "admin",
        )
    )
    return {"ranked_results": scored, "traces": traces}


@lru_cache(maxsize=1)
def build_matching_supervisor_graph():
    builder = StateGraph(MatchingState)
    builder.add_node("vision_analysis", _vision_node)
    builder.add_node("description_analysis", _description_node)
    builder.add_node("location_time_analysis", _location_time_node)
    builder.add_node("graph_intelligence", _graph_node)
    builder.add_node("multimodal_matching", _matching_node)
    builder.add_node("final_ranking", _ranking_node)

    builder.add_edge(START, "vision_analysis")
    builder.add_edge("vision_analysis", "description_analysis")
    builder.add_edge("description_analysis", "location_time_analysis")
    builder.add_edge("location_time_analysis", "graph_intelligence")
    builder.add_edge("graph_intelligence", "multimodal_matching")
    builder.add_edge("multimodal_matching", "final_ranking")
    builder.add_edge("final_ranking", END)
    return builder.compile()


class ClaimState(TypedDict, total=False):
    phase: str  # "open" | "evaluate"
    item_text: str
    claimant_statement: str
    category: str | None
    lost_text: str | None
    match_components: dict | None
    match_contradictions: list[str]
    private_checks: list[dict]
    checks: list[dict]
    answers: dict[int, str]
    secret: str
    contradictions: list[str]
    match_score: float
    claimant_id: int
    finder_id: int
    prior_claims_same_item: int
    competing_claims_same_item: int
    claims_last_24h: int
    investigation_data: dict
    verification_data: dict
    critic_data: dict
    triage_confidence: float
    next_status: str
    traces: list[Trace]


def _route_phase(state: ClaimState) -> str:
    return "open" if state.get("phase") == "open" else "evaluate"


def _investigation_node(state: ClaimState) -> ClaimState:
    out = InvestigationAgent().run(
        item_text=state["item_text"],
        claimant_statement=state["claimant_statement"],
        private_checks=state["private_checks"],
        category=state.get("category"),
        lost_text=state.get("lost_text"),
        match_components=state.get("match_components"),
        match_contradictions=state.get("match_contradictions"),
    )
    traces = [Trace("supervisor", "opened investigation", {"checks": len(state["private_checks"])}, "admin")]
    traces.extend(out.traces)
    return {"investigation_data": out.data, "traces": traces}


def _verification_node(state: ClaimState) -> ClaimState:
    out = VerificationAgent().run(
        checks=state["checks"],
        answers=state["answers"],
        secret=state["secret"],
    )
    return {"verification_data": out.data, "traces": list(out.traces)}


def _critic_node(state: ClaimState) -> ClaimState:
    ver = state["verification_data"]
    out = CriticAgent().run({
        "claimant_id": state["claimant_id"],
        "finder_id": state["finder_id"],
        "prior_claims_same_item": state.get("prior_claims_same_item", 0),
        "competing_claims_same_item": state.get("competing_claims_same_item", 0),
        "claims_last_24h": state.get("claims_last_24h", 0),
        "contradictions": state.get("contradictions", []),
        "pass_ratio": ver["pass_ratio"],
    })
    traces = list(state.get("traces", [])) + list(out.traces)
    return {"critic_data": out.data, "traces": traces}


def _supervisor_route_node(state: ClaimState) -> ClaimState:
    from .supervisor import triage_confidence

    ver = state["verification_data"]
    crit = state["critic_data"]
    conf = triage_confidence(
        state["match_score"],
        ver["pass_ratio"],
        len(state.get("contradictions", [])),
    )
    next_status = "escalated" if crit["recommendation"] == "escalate_to_admin" else "awaiting_admin_review"
    traces = list(state.get("traces", [])) + [
        Trace("supervisor", "routed claim", {"next_status": next_status, "triage_confidence": conf}, "admin")
    ]
    return {"triage_confidence": conf, "next_status": next_status, "traces": traces}


@lru_cache(maxsize=1)
def build_claim_supervisor_graph():
    builder = StateGraph(ClaimState)
    builder.add_node("investigation_node", _investigation_node)
    builder.add_node("verification_node", _verification_node)
    builder.add_node("critic_node", _critic_node)
    builder.add_node("supervisor_route", _supervisor_route_node)

    builder.add_conditional_edges(
        START,
        _route_phase,
        {"open": "investigation_node", "evaluate": "verification_node"},
    )
    builder.add_edge("investigation_node", END)
    builder.add_edge("verification_node", "critic_node")
    builder.add_edge("critic_node", "supervisor_route")
    builder.add_edge("supervisor_route", END)
    return builder.compile()
