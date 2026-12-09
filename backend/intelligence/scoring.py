"""Weighted baseline scoring, PyTorch Multimodal Fusion network, and TorchScript wrapper."""
from __future__ import annotations

import json
import os
from typing import Protocol

DEFAULT_WEIGHTS = {
    "visual": 0.28,
    "text": 0.24,
    "category": 0.14,
    "location": 0.14,
    "time": 0.10,
    "attributes": 0.05,
    "graph": 0.05,
}
COMPONENTS = tuple(DEFAULT_WEIGHTS)
LEGACY_COMPONENTS_6 = ("visual", "text", "category", "location", "time", "attributes")


class WeightError(ValueError):
    pass


def load_weights(raw: str | None = None) -> dict[str, float]:
    """Defaults merged with optional JSON overrides, normalised to sum to 1."""
    weights = dict(DEFAULT_WEIGHTS)
    if raw:
        try:
            overrides = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise WeightError(f"MATCH_WEIGHTS_JSON is not valid JSON: {exc}") from exc
        for key, value in overrides.items():
            if key not in weights:
                raise WeightError(f"unknown weight '{key}'")
            if not isinstance(value, (int, float)) or value < 0:
                raise WeightError(f"weight '{key}' must be a non-negative number")
            weights[key] = float(value)
    total = sum(weights.values())
    if total <= 0:
        raise WeightError("at least one weight must be positive")
    return {k: v / total for k, v in weights.items()}


def baseline_score(components: dict[str, float], weights: dict[str, float]) -> float:
    """Score = sum(weight_i * component_i) with normalised weights (0..1)."""
    return round(sum(weights[k] * components.get(k, 0.0) for k in weights), 4)


class FusionModel(Protocol):
    """Interface a trained PyTorch multimodal fusion model must satisfy."""

    name: str

    def predict(self, components: dict[str, float], context: dict) -> float: ...


def build_fusion_module(in_features: int = len(COMPONENTS)):
    """Construct the PyTorch multimodal fusion MLP architecture."""
    import torch.nn as nn

    class MultimodalFusionNet(nn.Module):
        def __init__(self, dim: int):
            super().__init__()
            self.net = nn.Sequential(
                nn.Linear(dim, 32),
                nn.LayerNorm(32),
                nn.GELU(),
                nn.Dropout(0.15),
                nn.Linear(32, 16),
                nn.GELU(),
                nn.Linear(16, 1),
                nn.Sigmoid(),
            )

        def forward(self, x):
            return self.net(x)

    return MultimodalFusionNet(in_features)


class TorchFusionModel:
    """Wraps a TorchScript module taking a (1, 7) or legacy (1, 6) feature tensor."""

    def __init__(self, module, name: str, metadata: dict | None = None):
        self.module = module
        self.name = name
        self.metadata = metadata or {}

    def predict(self, components: dict[str, float], context: dict) -> float:
        import torch

        vec7 = torch.tensor([[float(components.get(k, 0.0)) for k in COMPONENTS]], dtype=torch.float32)
        with torch.no_grad():
            try:
                out = self.module(vec7)
            except RuntimeError:
                vec6 = torch.tensor(
                    [[float(components.get(k, 0.0)) for k in LEGACY_COMPONENTS_6]], dtype=torch.float32
                )
                out = self.module(vec6)
        return float(max(0.0, min(1.0, out.reshape(-1)[0].item())))


def load_fusion_model(path: str) -> "FusionModel | None":
    """Return a fusion model from a TorchScript archive or PyTorch state_dict checkpoint."""
    if not path or not os.path.exists(path):
        return None
    meta_path = f"{path}.meta.json"
    meta = {}
    if os.path.exists(meta_path):
        with open(meta_path, encoding="utf-8") as fh:
            meta = json.load(fh)
    try:
        import torch

        try:
            ckpt = torch.load(path, map_location="cpu", weights_only=True)
            state = ckpt["state_dict"] if isinstance(ckpt, dict) and "state_dict" in ckpt else ckpt
            dim = int(ckpt.get("in_features", len(COMPONENTS))) if isinstance(ckpt, dict) else len(COMPONENTS)
            module = build_fusion_module(dim)
            module.load_state_dict(state)
            module.eval()
            return TorchFusionModel(module, name=f"pytorch:{os.path.basename(path)}", metadata=meta)
        except Exception:
            module = torch.jit.load(path, map_location="cpu")
            module.eval()
            return TorchFusionModel(module, name=f"torchscript:{os.path.basename(path)}", metadata=meta)
    except Exception:
        return None
