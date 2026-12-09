from __future__ import annotations

from intelligence.pipeline import ItemView, MatchResult, evaluate_pair

from .base import AgentOutput, Trace


class MatchingAgent:
    name = "matching"

    def run(
        self,
        lost: ItemView,
        found: ItemView,
        weights: dict,
        visual_encoder,
        fusion=None,
        text_encoder=None,
        graph_score: float = 0.0,
        graph_source: str = "heuristic-graph-overlap",
    ) -> AgentOutput:
        result: MatchResult = evaluate_pair(
            lost,
            found,
            weights,
            visual_encoder,
            fusion=fusion,
            text_encoder=text_encoder,
            graph_score=graph_score,
            graph_source=graph_source,
        )
        trace = Trace(
            self.name,
            "scored candidate",
            {
                "found_report_id": found.report_id,
                "score": result.score,
                "scoring_source": result.scoring_source,
                "visual_source": result.visual_source,
                "text_source": result.text_source,
                "graph_source": result.graph_source,
            },
            "admin",
        )
        return AgentOutput(result, [trace])
