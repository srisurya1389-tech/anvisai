from __future__ import annotations

from intelligence.features import location_compatibility, time_compatibility

from .base import AgentOutput, Trace


class LocationTimeAgent:
    name = "location_time"

    def run(self, lost: dict, found: dict) -> AgentOutput:
        loc = location_compatibility(lost.get("location_id"), lost.get("zone"),
                                     found.get("location_id"), found.get("zone"))
        timing, note = time_compatibility(lost.get("occurred_at"), found.get("occurred_at"))
        data = {"location_score": loc, "time_score": timing, "time_note": note}
        return AgentOutput(data, [Trace(self.name, "assessed location and time", data, "admin")])
