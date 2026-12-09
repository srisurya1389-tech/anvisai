from __future__ import annotations

from .base import AgentOutput, Trace

HIGH = {"claimant_is_finder"}


class CriticAgent:
    """Fraud and critic checks. Advisory: recommends escalation, never decides."""

    name = "critic"

    def run(self, ctx: dict) -> AgentOutput:
        flags = []
        if ctx["claimant_id"] == ctx["finder_id"]:
            flags.append("claimant_is_finder")
        if ctx.get("prior_claims_same_item", 0) >= 2:
            flags.append("multiple_claims_same_item")
        if ctx.get("competing_claims_same_item", 0) >= 1:
            flags.append("competing_claims_on_item")
        if ctx.get("claims_last_24h", 0) >= 5:
            flags.append("claim_burst")
        if ctx.get("contradictions"):
            flags.append("attribute_contradiction")
        if ctx.get("pass_ratio") is not None and ctx["pass_ratio"] < 0.5:
            flags.append("low_verification_pass_ratio")
        escalate = bool(HIGH & set(flags)) or len(flags) >= 2
        data = {
            "flags": flags,
            "recommendation": "escalate_to_admin" if escalate else "awaiting_admin_review",
            "note": "Critic output is advisory. Only an administrator can approve ownership.",
        }
        return AgentOutput(data, [Trace(self.name, "critic review", {"flags": flags}, "admin")])
