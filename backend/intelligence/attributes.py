"""Distinctive attribute extraction (colour, brand, identifying digits, marks)."""
from __future__ import annotations

import re

from .text import BRANDS, COLOR_ALIASES, COLORS, canonical_tokens

MARK_WORDS = frozenset({
    "scratch", "dent", "dented", "sticker", "crack", "cracked",
    "engraving", "engraved", "tear", "torn", "stain", "patch",
    "monogram", "initial", "keychain", "charm", "lanyard", "zipper",
    "chipped", "faded", "scuff", "scuffed", "peeling", "strap",
})


def extract_attributes(text: str) -> dict[str, list[str]]:
    raw = text or ""
    words = re.findall(r"[a-z]+", raw.lower())
    colors = sorted({COLOR_ALIASES.get(w, w) for w in words if COLOR_ALIASES.get(w, w) in COLORS})
    tokens = canonical_tokens(raw)
    serials = set(re.findall(r"\d{4,}", raw))
    serials |= {s.lower() for s in re.findall(r"\b[a-z]{1,4}-?\d{3,}[a-z0-9]*\b", raw, flags=re.IGNORECASE)}
    return {
        "colors": colors,
        "brands": sorted(tokens & BRANDS),
        "numbers": sorted(serials),
        "marks": sorted(tokens & MARK_WORDS),
    }


def attribute_similarity(first: dict, second: dict) -> tuple[float, list[str], list[str]]:
    """Compare two attribute dicts.

    Returns (score 0..1, matches, contradictions). Score is the mean over the
    dimensions where both sides provide information; 0.0 if none do.
    """
    matches: list[str] = []
    contradictions: list[str] = []
    dims: list[float] = []

    a_col, b_col = set(first["colors"]), set(second["colors"])
    if a_col and b_col:
        if a_col & b_col:
            matches.append(f"colour: {', '.join(sorted(a_col & b_col))}")
            dims.append(len(a_col & b_col) / len(a_col | b_col))
        else:
            contradictions.append(
                f"colour differs ({', '.join(sorted(a_col))} vs {', '.join(sorted(b_col))})"
            )
            dims.append(0.0)

    a_brand, b_brand = set(first["brands"]), set(second["brands"])
    if a_brand and b_brand:
        if a_brand & b_brand:
            matches.append(f"brand: {', '.join(sorted(a_brand & b_brand))}")
            dims.append(1.0)
        else:
            contradictions.append("brand differs")
            dims.append(0.0)

    a_num, b_num = set(first["numbers"]), set(second["numbers"])
    if a_num and b_num:
        if a_num & b_num:
            matches.append("identifying digits match")
            dims.append(1.0)
        else:
            contradictions.append("identifying digits differ")
            dims.append(0.0)

    a_marks, b_marks = set(first.get("marks", [])), set(second.get("marks", []))
    if a_marks and b_marks:
        if a_marks & b_marks:
            matches.append(f"distinctive marks: {', '.join(sorted(a_marks & b_marks))}")
            dims.append(len(a_marks & b_marks) / len(a_marks | b_marks))
        else:
            dims.append(0.2)

    score = round(sum(dims) / len(dims), 4) if dims else 0.0
    return score, matches, contradictions
