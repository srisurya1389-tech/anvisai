from __future__ import annotations

from .base import AgentOutput, Trace


class RecoveryAgent:
    """Produces pickup guidance. It never issues or confirms recovery codes."""

    name = "recovery"

    def run(self, *, claim_status: str, item_title: str, code_ttl_hours: int) -> AgentOutput:
        steps = [
            "Staff confirm the claimant's identity against their university or ID record.",
            "Staff issue a one-time recovery code only after approving the claim.",
            f"The code expires after {code_ttl_hours} hours and works once.",
            "Staff enter the code to confirm recovery; the claim is then closed.",
        ]
        data = {"item": item_title, "status": claim_status, "instructions": steps, "issues_codes": False}
        return AgentOutput(data, [Trace(self.name, "prepared pickup guidance", {"status": claim_status}, "admin")])
