"""Visual encoders.

FallbackVisualEncoder is always available (average hash + colour histogram,
no model weights). ClipVisualEncoder is used when VISUAL_MODEL_ENABLED is true
AND open_clip/torch load successfully; otherwise the fallback is used and the
reason is reported by build_visual_encoder().
"""
from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Protocol, Sequence

from PIL import Image


def _pixel_data(img: Image.Image):
    """Compatibility helper for Pillow 13+ (get_flattened_data) and older versions."""
    getter = getattr(img, "get_flattened_data", None)
    return list(getter()) if callable(getter) else list(img.getdata())


def _compute_ahash_and_hist(img: Image.Image) -> tuple[int, tuple[float, ...]]:
    rgb = img.convert("RGB")
    gray = _pixel_data(rgb.resize((8, 8), Image.Resampling.LANCZOS).convert("L"))
    avg = sum(gray) / len(gray)
    bits = 0
    for i, p in enumerate(gray):
        if p >= avg:
            bits |= 1 << i
    hist = [0] * 64
    for r, g, b in _pixel_data(rgb.resize((64, 64), Image.Resampling.BILINEAR)):
        hist[(r >> 6) * 16 + (g >> 6) * 4 + (b >> 6)] += 1
    total = float(sum(hist))
    return bits, tuple(round(h / total, 6) for h in hist)


@dataclass(frozen=True)
class VisualSignature:
    ahash: int = 0
    hist: tuple[float, ...] = ()
    embedding: tuple[float, ...] = ()

    def to_dict(self) -> dict:
        return {"ahash": self.ahash, "hist": list(self.hist), "embedding": list(self.embedding)}

    @classmethod
    def from_dict(cls, d: dict) -> "VisualSignature":
        return cls(int(d.get("ahash", 0)), tuple(d.get("hist", [])), tuple(d.get("embedding", [])))


class VisualEncoder(Protocol):
    name: str
    is_model: bool

    def signature(self, image_bytes: bytes) -> VisualSignature: ...

    def similarity(self, a: VisualSignature, b: VisualSignature) -> float: ...


class FallbackVisualEncoder:
    name = "fallback-ahash-colour-histogram"
    is_model = False

    def signature(self, image_bytes: bytes) -> VisualSignature:
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        bits, hist = _compute_ahash_and_hist(img)
        return VisualSignature(ahash=bits, hist=hist)

    def similarity(self, a: VisualSignature, b: VisualSignature) -> float:
        if not a.hist or not b.hist:
            return 0.0
        hash_sim = 1 - bin(a.ahash ^ b.ahash).count("1") / 64
        intersection = sum(min(x, y) for x, y in zip(a.hist, b.hist))
        return round(0.5 * hash_sim + 0.5 * intersection, 4)


class ClipVisualEncoder:
    """OpenCLIP visual + cross-modal text encoder (requires torch + open_clip)."""

    is_model = True

    def __init__(self, model_name: str, pretrained: str):
        import open_clip  # noqa: WPS433 - optional dependency
        import torch

        self.torch = torch
        self.open_clip = open_clip
        self.model_name = model_name
        self.pretrained = pretrained
        self.name = f"open_clip:{model_name}:{pretrained}"
        self.model, _, self.preprocess = open_clip.create_model_and_transforms(
            model_name, pretrained=pretrained
        )
        self.tokenizer = open_clip.get_tokenizer(model_name)
        self.model.eval()
        self._fallback = FallbackVisualEncoder()

    def signature(self, image_bytes: bytes) -> VisualSignature:
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        bits, hist = _compute_ahash_and_hist(img)
        with self.torch.no_grad():
            emb = self.model.encode_image(self.preprocess(img).unsqueeze(0))[0]
        emb = emb / emb.norm().clamp(min=1e-12)
        return VisualSignature(
            ahash=bits,
            hist=hist,
            embedding=tuple(float(x) for x in emb.tolist()),
        )

    def encode_text(self, text: str) -> tuple[float, ...]:
        tokens = self.tokenizer([text or ""])
        with self.torch.no_grad():
            emb = self.model.encode_text(tokens)[0]
        emb = emb / emb.norm().clamp(min=1e-12)
        return tuple(float(x) for x in emb.tolist())

    def cross_modal_similarity(self, text: str, image_sig: VisualSignature) -> float:
        if not image_sig.embedding or not (text or "").strip():
            return 0.0
        t_emb = self.encode_text(text)
        cos = sum(x * y for x, y in zip(t_emb, image_sig.embedding))
        # CLIP text-image cosine typically lies in ~[0.15, 0.35]; scale cleanly into [0, 1]
        return round(max(0.0, min(1.0, (cos - 0.10) / 0.25)), 4)

    def similarity(self, a: VisualSignature, b: VisualSignature) -> float:
        if a.embedding and b.embedding:
            cos = sum(x * y for x, y in zip(a.embedding, b.embedding))
            return round(max(0.0, min(1.0, (cos + 1) / 2)), 4)
        # Graceful degradation for older uploaded signatures without CLIP embeddings
        return self._fallback.similarity(a, b)


def multi_image_similarity(
    sigs_a: Sequence[VisualSignature],
    sigs_b: Sequence[VisualSignature],
    visual_encoder: VisualEncoder | None,
) -> float:
    """Best pairwise similarity across all uploaded photos on two reports."""
    if not sigs_a or not sigs_b or visual_encoder is None:
        return 0.0
    scores = [visual_encoder.similarity(a, b) for a in sigs_a for b in sigs_b]
    return round(max(scores), 4) if scores else 0.0


def build_visual_encoder(enabled: bool, model_name: str, pretrained: str):
    """Return (encoder, status). Falls back cleanly and reports the reason."""
    if enabled:
        try:
            enc = ClipVisualEncoder(model_name, pretrained)
            return enc, {"mode": "model", "name": enc.name, "reason": "loaded"}
        except Exception as exc:  # missing torch/open_clip or weights unavailable
            reason = f"model unavailable, using fallback: {type(exc).__name__}: {str(exc)[:160]}"
    else:
        reason = "visual model disabled (VISUAL_MODEL_ENABLED=false)"
    fb = FallbackVisualEncoder()
    return fb, {"mode": "fallback", "name": fb.name, "reason": reason}
