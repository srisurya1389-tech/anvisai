from __future__ import annotations

from intelligence.attributes import extract_attributes

from .base import AgentOutput, Trace


class DescriptionAgent:
    """Extracts structured features from free text for ItemFeature rows."""

    name = "description"

    def run(self, text: str, is_public: bool = True) -> AgentOutput:
        attrs = extract_attributes(text)
        features = []
        for key, values in attrs.items():
            for value in values:
                features.append({"key": key.rstrip("s"), "value": value, "is_public": is_public})
        return AgentOutput(
            {"attributes": attrs, "features": features},
            [Trace(self.name, "extracted attributes", {"count": len(features)}, "admin")],
        )
