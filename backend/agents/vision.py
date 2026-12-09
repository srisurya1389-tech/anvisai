from __future__ import annotations

from intelligence.visual import VisualSignature

from .base import AgentOutput, Trace

REFERENCE_COLOURS = {
    "black": (0, 0, 0), "white": (255, 255, 255), "grey": (128, 128, 128),
    "red": (200, 30, 30), "green": (40, 160, 60), "blue": (30, 70, 200),
    "yellow": (240, 220, 40), "orange": (240, 140, 30), "purple": (130, 60, 170),
    "pink": (240, 130, 180), "brown": (120, 70, 30), "beige": (220, 200, 160),
}


def _bin_to_rgb(index: int) -> tuple[int, int, int]:
    return ((index // 16) * 64 + 32, ((index // 4) % 4) * 64 + 32, (index % 4) * 64 + 32)


def _nearest_colour(rgb: tuple[int, int, int]) -> str:
    return min(REFERENCE_COLOURS, key=lambda n: sum((a - b) ** 2 for a, b in zip(REFERENCE_COLOURS[n], rgb)))


class VisionAgent:
    """Describes dominant colours from the colour histogram (approximate)."""

    name = "vision"

    def run(self, signature: VisualSignature | None) -> AgentOutput:
        if signature is None or not signature.hist:
            data = {"available": False, "dominant_colours": []}
        else:
            top = sorted(range(len(signature.hist)), key=lambda i: -signature.hist[i])[:3]
            names = []
            for i in top:
                n = _nearest_colour(_bin_to_rgb(i))
                if n not in names:
                    names.append(n)
            data = {"available": True, "dominant_colours": names}
        return AgentOutput(data, [Trace(self.name, "described image", data, "admin")])
