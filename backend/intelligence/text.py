"""Text normalisation, fallback lexical similarity, and Sentence-Transformer semantic encoder."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Protocol

STOPWORDS = frozenset(
    "a an and are as at be by for from has have i in is it its my of on or the this "
    "that to was were with near found lost item please some very there here".split()
)

SYNONYMS = {
    "purse": "wallet", "billfold": "wallet",
    "mobile": "phone", "cellphone": "phone", "smartphone": "phone", "iphone": "phone",
    "backpack": "bag", "rucksack": "bag", "knapsack": "bag", "handbag": "bag", "satchel": "bag",
    "keychain": "keys", "keyring": "keys", "key": "keys",
    "spectacles": "glasses", "specs": "glasses", "eyeglasses": "glasses",
    "earphones": "earbuds", "earphone": "earbuds", "earpods": "earbuds", "airpods": "earbuds",
    "flask": "bottle", "tumbler": "bottle", "sipper": "bottle",
}

COLORS = frozenset({
    "black", "white", "red", "blue", "green", "yellow", "pink", "purple", "grey",
    "brown", "orange", "silver", "gold", "maroon", "navy", "beige", "cream", "teal",
})
COLOR_ALIASES = {"gray": "grey", "violet": "purple", "golden": "gold", "silvery": "silver"}

BRANDS = frozenset({
    "apple", "samsung", "dell", "hp", "lenovo", "asus", "acer", "sony", "boat", "noise",
    "nike", "adidas", "puma", "fossil", "casio", "titan", "logitech", "levis",
    "wildcraft", "skybags", "milton", "tupperware", "anker", "jbl", "bose", "beats",
    "hydroflask", "stanley", "yeti", "rayban", "oakley", "herschel", "samsonite", "kindle",
})


def _singularise(word: str) -> str:
    if len(word) > 4 and word.endswith(("ches", "shes", "xes", "zes")):
        return word[:-2]
    if len(word) > 4 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def tokenize(text: str) -> list[str]:
    """Lower-case word tokens with stopwords removed, light plural normalisation, and synonyms canonicalised."""
    out: list[str] = []
    for word in re.findall(r"[a-z0-9]+", (text or "").lower()):
        if len(word) < 2 or word in STOPWORDS:
            continue
        canon = SYNONYMS.get(word, word)
        out.append(_singularise(canon))
    return out


def canonical_tokens(text: str) -> set[str]:
    return set(tokenize(text))


def text_similarity(a: str, b: str) -> float:
    """Fallback text similarity: Jaccard overlap of canonical tokens (0..1)."""
    set_a, set_b = canonical_tokens(a), canonical_tokens(b)
    if not set_a or not set_b:
        return 0.0
    return round(len(set_a & set_b) / len(set_a | set_b), 4)


@dataclass(frozen=True)
class TextSignature:
    embedding: tuple[float, ...] = ()

    def to_dict(self) -> dict:
        return {"embedding": list(self.embedding)}

    @classmethod
    def from_dict(cls, d: dict | None) -> "TextSignature":
        if not d:
            return cls()
        return cls(tuple(float(x) for x in d.get("embedding", [])))


class TextEncoder(Protocol):
    name: str
    is_model: bool

    def encode(self, text: str) -> TextSignature: ...

    def similarity(
        self,
        a_text: str,
        b_text: str,
        sig_a: TextSignature | None = None,
        sig_b: TextSignature | None = None,
    ) -> float: ...


class FallbackTextEncoder:
    name = "fallback-token-jaccard"
    is_model = False

    def encode(self, text: str) -> TextSignature:
        return TextSignature()

    def similarity(
        self,
        a_text: str,
        b_text: str,
        sig_a: TextSignature | None = None,
        sig_b: TextSignature | None = None,
    ) -> float:
        return text_similarity(a_text, b_text)


class SentenceTransformerTextEncoder:
    """Pretrained Sentence-Transformers semantic encoder."""

    is_model = True

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        from sentence_transformers import SentenceTransformer

        self.model_name = model_name
        self.name = f"sentence-transformers:{model_name}"
        try:
            # Prefer cached weights first to avoid multi-second HuggingFace Hub retry stalls offline
            self.model = SentenceTransformer(model_name, device="cpu", local_files_only=True)
        except Exception:
            self.model = SentenceTransformer(model_name, device="cpu")

    def encode(self, text: str) -> TextSignature:
        cleaned = (text or "").strip()
        if not cleaned:
            return TextSignature()
        vec = self.model.encode([cleaned], normalize_embeddings=True)[0]
        return TextSignature(embedding=tuple(float(x) for x in vec.tolist()))

    def similarity(
        self,
        a_text: str,
        b_text: str,
        sig_a: TextSignature | None = None,
        sig_b: TextSignature | None = None,
    ) -> float:
        if not (a_text or "").strip() or not (b_text or "").strip():
            return 0.0
        ea = sig_a.embedding if sig_a and sig_a.embedding else self.encode(a_text).embedding
        eb = sig_b.embedding if sig_b and sig_b.embedding else self.encode(b_text).embedding
        if not ea or not eb:
            return text_similarity(a_text, b_text)
        cos = sum(x * y for x, y in zip(ea, eb))
        if math.isnan(cos):
            return text_similarity(a_text, b_text)
        # Clamp cosine similarity to [0, 1] and combine lightly with lexical overlap for exact serials/brands
        semantic = max(0.0, min(1.0, cos))
        lexical = text_similarity(a_text, b_text)
        return round(0.85 * semantic + 0.15 * lexical, 4)


def build_text_encoder(enabled: bool, model_name: str = "all-MiniLM-L6-v2"):
    """Return (encoder, status). Falls back cleanly if model cannot load."""
    if enabled:
        try:
            enc = SentenceTransformerTextEncoder(model_name)
            return enc, {"mode": "model", "name": enc.name, "reason": "loaded"}
        except Exception as exc:
            reason = f"model unavailable, using fallback: {type(exc).__name__}: {str(exc)[:160]}"
    else:
        reason = "text model disabled (TEXT_MODEL_ENABLED=false)"
    fb = FallbackTextEncoder()
    return fb, {"mode": "fallback", "name": fb.name, "reason": reason}
