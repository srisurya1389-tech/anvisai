from __future__ import annotations

from intelligence.discovery import discover_evidence

from .base import AgentOutput, Trace


class InvestigationAgent:
    """Active Evidence Discovery Engine: identifies gaps, contradictions, and ranks diagnostic checks.

    Private finder content is never placed in claimant-visible output. Questions
    are finder-authored prompts (validated not to contain their answers) ordered
    by independent diagnostic information value.
    """

    name = "investigation"

    def run(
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
        data = discover_evidence(
            item_text=item_text,
            claimant_statement=claimant_statement,
            private_checks=private_checks,
            category=category,
            lost_text=lost_text,
            match_components=match_components,
            match_contradictions=match_contradictions,
        )
        questions = data["questions"]
        traces = [
            Trace(
                self.name,
                "active evidence discovery completed",
                {
                    "matching": data["matching_attributes"],
                    "missing": data["missing_evidence"],
                    "contradictions": data["contradictions"],
                    "evidence_completeness": data["evidence_completeness"],
                    "selected_checks": [
                        {
                            "private_evidence_id": q["private_evidence_id"],
                            "diagnostic_score": q["diagnostic_score"],
                            "reasons": q["diagnostic_reasons"],
                        }
                        for q in questions
                    ],
                },
                "admin",
            ),
            Trace(
                self.name,
                "prepared ownership verification",
                {"message": f"{len(questions)} verification question(s) ready. Please answer them to continue."},
                "claimant",
            ),
        ]
        return AgentOutput(data, traces)
