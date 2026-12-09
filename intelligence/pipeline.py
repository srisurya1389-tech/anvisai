"""Candidate scoring pipeline. Uses public item data only, never private evidence."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from .attributes import attribute_similarity, extract_attributes
from .features import category_compatibility, location_compatibility, time_compatibility
from .scoring import baseline_score
from .text import TextSignature, text_similarity
from .visual import VisualSignature, multi_image_similarity

CONTRADICTION_PENALTY = 0.8
DISCLAIMER = "Similarity is a triage signal only. It is not proof of ownership; staff verify every claim."


@dataclass(frozen=True)
class ItemView:
    report_id: int
    category: str | None
    location_id: int | None
    location_zone: str | None
    occurred_at: datetime | None
    text: str
    visual: VisualSignature | None = None
    visuals: tuple[VisualSignature, ...] = field(default_factory=tuple)
    text_sig: TextSignature | None = None

    def all_visuals(self) -> tuple[VisualSignature, ...]:
        if self.visuals:
            return self.visuals
        if self.visual is not None:
            return (self.visual,)
        return ()


@dataclass
class MatchResult:
    score: float
    components: dict
    contradictions: list
    matched_attributes: list
    explanation: list
    scoring_source: str
    visual_source: str
    text_source: str = "fallback-token-jaccard"
    graph_source: str = "heuristic-graph-overlap"

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def evaluate_pair(
    lost: ItemView,
    found: ItemView,
    weights: dict,
    visual_encoder,
    fusion=None,
    text_encoder=None,
    graph_score: float = 0.0,
    graph_source: str = "heuristic-graph-overlap",
) -> MatchResult:
    attr_score, matched, contradictions = attribute_similarity(
        extract_attributes(lost.text), extract_attributes(found.text)
    )

    explanation: list[str] = []
    lost_imgs = lost.all_visuals()
    found_imgs = found.all_visuals()
    if lost_imgs and found_imgs and visual_encoder is not None:
        visual = multi_image_similarity(lost_imgs, found_imgs, visual_encoder)
        visual_source = visual_encoder.name
        explanation.append(f"Image similarity {visual:.2f} ({visual_source}).")
    elif (
        hasattr(visual_encoder, "cross_modal_similarity")
        and (found_imgs or lost_imgs)
        and (lost.text.strip() or found.text.strip())
    ):
        # Cross-modal CLIP fallback when only one report includes a photo
        if found_imgs and lost.text.strip():
            visual = max(visual_encoder.cross_modal_similarity(lost.text, img) for img in found_imgs)
        elif lost_imgs and found.text.strip():
            visual = max(visual_encoder.cross_modal_similarity(found.text, img) for img in lost_imgs)
        else:
            visual = 0.0
        visual_source = f"{visual_encoder.name}:cross-modal"
        explanation.append(f"Cross-modal text-image similarity {visual:.2f} ({visual_source}).")
    else:
        visual, visual_source = 0.0, "none"
        explanation.append("No comparable image pair; visual component is 0.")

    if text_encoder is not None:
        text = text_encoder.similarity(lost.text, found.text, lost.text_sig, found.text_sig)
        text_source = text_encoder.name
    else:
        text = text_similarity(lost.text, found.text)
        text_source = "fallback-token-jaccard"

    category = category_compatibility(lost.category, found.category)
    location = location_compatibility(lost.location_id, lost.location_zone, found.location_id, found.location_zone)
    timing, time_note = time_compatibility(lost.occurred_at, found.occurred_at)

    components = {
        "visual": round(visual, 4),
        "text": round(text, 4),
        "category": category,
        "location": location,
        "time": timing,
        "attributes": attr_score,
        "graph": round(float(graph_score), 4),
    }
    penalty = CONTRADICTION_PENALTY ** len(contradictions)
    if fusion is not None:
        raw = fusion.predict(components, {"matched": matched})
        scoring_source = f"fusion:{fusion.name}"
    else:
        raw = baseline_score(components, weights)
        scoring_source = "baseline"
    score = round(max(0.0, min(1.0, raw * penalty)), 4)

    explanation.append(f"Category compatibility {category:.2f}.")
    explanation.append(f"Location compatibility {location:.2f}.")
    explanation.append(f"Time: {time_note}.")
    explanation.append(f"Text similarity {text:.2f} ({text_source}).")
    explanation.append(f"Graph link signal {components['graph']:.2f} ({graph_source}).")
    if matched:
        explanation.append("Matching attributes: " + "; ".join(matched) + ".")
    if contradictions:
        explanation.append("Contradictions (score penalised): " + "; ".join(contradictions) + ".")
    explanation.append(DISCLAIMER)

    return MatchResult(
        score=score,
        components=components,
        contradictions=contradictions,
        matched_attributes=matched,
        explanation=explanation,
        scoring_source=scoring_source,
        visual_source=visual_source,
        text_source=text_source,
        graph_source=graph_source,
    )
