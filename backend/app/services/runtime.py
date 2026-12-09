from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from intelligence.checkpoints import list_checkpoints, load_checkpoint_metadata
from intelligence.gnn import load_gnn_engine
from intelligence.scoring import load_fusion_model, load_weights
from intelligence.text import build_text_encoder
from intelligence.visual import build_visual_encoder

from ..config import get_settings


@dataclass
class Runtime:
    visual: Any
    text: Any
    weights: dict
    fusion: Any
    gnn: Any
    status: dict
    secret: str


@lru_cache
def get_runtime() -> Runtime:
    s = get_settings()
    visual, visual_status = build_visual_encoder(
        s.visual_model_enabled, s.visual_model_name, s.visual_model_pretrained
    )
    text, text_status = build_text_encoder(s.text_model_enabled, s.text_model_name)
    weights = load_weights(s.match_weights_json or None)
    fusion = load_fusion_model(s.fusion_model_path)
    fusion_meta = load_checkpoint_metadata(s.fusion_model_path) if fusion else None
    gnn, gnn_status = load_gnn_engine(s.gnn_model_path)
    gnn_meta = load_checkpoint_metadata(s.gnn_model_path) if gnn.is_model else None

    status = {
        "visual_encoder": visual_status,
        "text_encoder": text_status,
        "scoring": {
            "mode": "fusion-model" if fusion else "baseline",
            "name": fusion.name if fusion else None,
            "weights": weights,
            "metadata": fusion_meta,
            "reason": "no trained fusion model loaded" if fusion is None else "loaded",
        },
        "gnn": {**gnn_status, "metadata": gnn_meta},
        "agents": {
            "mode": "langgraph",
            "reason": "LangGraph StateGraph supervisor orchestrating Vision, Description, LocationTime, Graph, Matching, Investigation, Verification, and Critic agents",
        },
        "checkpoints": list_checkpoints(s.checkpoints_dir),
        "demo_mode": s.demo_mode,
    }
    return Runtime(
        visual=visual,
        text=text,
        weights=weights,
        fusion=fusion,
        gnn=gnn,
        status=status,
        secret=s.secret_key,
    )


def reset_runtime() -> None:
    get_runtime.cache_clear()
