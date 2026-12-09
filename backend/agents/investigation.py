from __future__ import annotations

from intelligence.attributes import attribute_similarity, extract_attributes

from .base import AgentOutput, Trace


class InvestigationAgent:
    """Identifies matching attributes, missing evidence, contradictions and safe questions.

    Private finder content is never placed in claimant-visible output. Questions
    are the finder-authored prompts (validated not to contain their answers).
    """

    name = "investigation"

    def run(self, *, item_text: str, claimant_statement: str, private_checks: list[dict]) -> AgentOutput:
        public = extract_attributes(item_text)
        claimed = extract_attributes(claimant_statement)
        _, matched, contradictions = attribute_similarity(claimed, public)

        missing = []
        prompts = []
        if public["colors"] and not claimed["colors"]:
            missing.append("claimant has not described the colour")
            prompts.append("What colour is the item?")
        if public["brands"] and not claimed["brands"]:
            missing.append("claimant has not described the brand")
            prompts.append("What brand or make is the item?")
        if public["numbers"] and not claimed["numbers"]:
            missing.append("claimant has not provided identifying digits")
        prompts.append("Describe any marks, wear or stickers on the item.")
        if private_checks:
            missing.append(f"{len(private_checks)} verification question(s) must be answered")

        questions = [{"private_evidence_id": c["private_evidence_id"], "question": c["question"]}
                     for c in private_checks]
        data = {
            "matching_attributes": matched,
            "missing_evidence": missing,
            "contradictions": contradictions,
            "questions": questions,
            "prompts": prompts,
        }
        traces = [
            Trace(self.name, "identified attributes, gaps and contradictions",
                  {"matching": matched, "missing": missing, "contradictions": contradictions}, "admin"),
            Trace(self.name, "prepared ownership verification",
                  {"message": f"{len(questions)} verification question(s) ready. Please answer them to continue."},
                  "claimant"),
        ]
        return AgentOutput(data, traces)
