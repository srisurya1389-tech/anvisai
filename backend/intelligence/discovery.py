"""Active Evidence Discovery Engine.

Analyses public item metadata, match modality signals, contradictions, and
claimant statement coverage to identify missing verification evidence and
rank finder-authored private questions by independent diagnostic value.
Never exposes private answers and never approves ownership.
"""
from __future__ import annotations

from .attributes import attribute_similarity, extract_attributes
from .text import canonical_tokens

CATEGORY_EVIDENCE_SCHEMA: dict[str, list[tuple[frozenset[str], str, str]]] = {
    "electronics": [
        (frozenset({"serial", "imei", "model", "engraved", "engraving"}), "device model or serial digits", "Provide the device model or partial serial/identifying digits if known."),
        (frozenset({"case", "cover", "wallpaper", "lockscreen", "sticker", "scratch"}), "protective case, wallpaper, or wear marks", "Describe any protective case, screen mark, sticker, or lock-screen detail."),
    ],
    "wallets_cards": [
        (frozenset({"card", "cards", "id", "slot", "cash", "receipt", "photo", "pocket"}), "wallet contents or card slots", "What cards, notes, or small items were stored inside the wallet?"),
        (frozenset({"leather", "fabric", "zip", "zipper", "bifold", "trifold", "button"}), "material or closure style", "Describe the material, closure style, or interior pocket layout."),
    ],
    "bags": [
        (frozenset({"pocket", "compartment", "zipper", "tag", "keychain", "laptop", "notebook"}), "bag contents or compartment tags", "What items or tags were inside the main or front compartment?"),
        (frozenset({"strap", "patch", "stain", "tear", "sticker", "pin"}), "straps, pins, or wear", "Describe any pins, patches, keychain attachments, or strap wear."),
    ],
    "keys": [
        (frozenset({"keyring", "keychain", "fob", "tag", "lanyard", "number"}), "key count, fob, or keychain tag", "How many keys are on the ring and what fob, lanyard, or tag is attached?"),
    ],
    "id_documents": [
        (frozenset({"department", "issuer", "card", "holder", "sleeve", "lanyard", "photo"}), "issuing body or sleeve details", "Name the issuing department or any card sleeve/lanyard detail."),
    ],
    "water_bottle": [
        (frozenset({"cap", "lid", "straw", "sticker", "dent", "scratch", "steel", "plastic"}), "cap style, stickers, or dents", "Describe the lid/cap style and any stickers, dents, or engravings."),
    ],
    "eyewear": [
        (frozenset({"frame", "lens", "case", "prescription", "metal", "tortoise", "hinge"}), "frame material or case details", "Describe the frame material, nose-pad/hinge style, or case if any."),
    ],
    "jewellery_watch": [
        (frozenset({"dial", "strap", "clasp", "engraving", "stone", "carving", "size"}), "dial, clasp, or engraving details", "Describe the clasp, dial markings, or any engraving on the piece."),
    ],
}

GENERIC_EVIDENCE_PROMPT = "Describe any hidden markings, interior contents, wear patterns, or accessories only the owner would know."


def _score_question_diagnostic_value(
    question: str,
    claimant_tokens: set[str],
    missing_gap_tokens: set[str],
) -> tuple[float, list[str]]:
    """Estimate information gain of a finder-authored question.

    Prioritises questions probing concepts NOT already volunteered in the claimant's
    statement and targeting identified evidence gaps.
    """
    q_tokens = canonical_tokens(question)
    if not q_tokens:
        return 0.3, ["baseline verification prompt"]
    already_volunteered = q_tokens & claimant_tokens
    novelty = 1.0 - (len(already_volunteered) / len(q_tokens))
    gap_hits = q_tokens & missing_gap_tokens
    score = round(0.55 * novelty + 0.30 * min(1.0, len(gap_hits) / 2.0) + 0.15 * min(1.0, len(q_tokens) / 5.0), 4)
    reasons: list[str] = []
    if novelty >= 0.7:
        reasons.append("probes unmentioned detail")
    elif already_volunteered:
        reasons.append("partially discussed in claimant statement")
    if gap_hits:
        reasons.append(f"addresses gap ({', '.join(sorted(gap_hits)[:3])})")
    return score, reasons or ["independent check"]


def discover_evidence(
    *,
    item_text: str,
    claimant_statement: str,
    private_checks: list[dict],
    category: str | None = None,
    lost_text: str | None = None,
    match_components: dict | None = None,
    match_contradictions: list[str] | None = None,
) -> dict:
    """Identify matching attributes, missing evidence gaps, targeted prompts, and ranked questions."""
    public = extract_attributes(item_text)
    claimed_combined = f"{claimant_statement or ''} {lost_text or ''}".strip()
    claimed_stmt_only = extract_attributes(claimant_statement)
    claimed_all = extract_attributes(claimed_combined)

    _, matched, attr_contradictions = attribute_similarity(claimed_all, public)
    contradictions = list(dict.fromkeys([*(match_contradictions or []), *attr_contradictions]))

    missing: list[str] = []
    prompts: list[str] = []
    gap_tokens: set[str] = set()

    expected_dims = 0
    covered_dims = 0

    if public["colors"]:
        expected_dims += 1
        if claimed_stmt_only["colors"]:
            covered_dims += 1
        else:
            missing.append("claimant statement has not specified the item colour")
            prompts.append("What is the primary colour (and any secondary trim colour) of the item?")
            gap_tokens.update({"color", "colour", "trim"})

    if public["brands"]:
        expected_dims += 1
        if claimed_stmt_only["brands"]:
            covered_dims += 1
        else:
            missing.append("claimant statement has not named the brand or make")
            prompts.append("What brand, manufacturer, or label is on the item?")
            gap_tokens.update({"brand", "make", "label", "logo"})

    if public["numbers"]:
        expected_dims += 1
        if claimed_stmt_only["numbers"]:
            covered_dims += 1
        else:
            missing.append("claimant has not supplied identifying digits or serial codes")
            prompts.append("Share any serial, ID, model, or locker digits you remember.")
            gap_tokens.update({"serial", "number", "digit", "code"})

    if public.get("marks"):
        expected_dims += 1
        if claimed_stmt_only.get("marks"):
            covered_dims += 1
        else:
            missing.append("claimant has not described surface wear, stickers, or distinguishing marks")
            gap_tokens.add("mark")

    # Category-specific evidence probes against claimant statement tokens
    stmt_tokens = canonical_tokens(claimant_statement)
    for expected_terms, gap_label, prompt_text in CATEGORY_EVIDENCE_SCHEMA.get(category or "", []):
        expected_dims += 1
        if stmt_tokens & expected_terms:
            covered_dims += 1
        else:
            missing.append(f"unverified {gap_label}")
            prompts.append(prompt_text)
            gap_tokens.update(expected_terms)

    # Match modality & contradiction analysis
    if match_components:
        if float(match_components.get("visual", 0.0)) <= 0.0:
            missing.append("visual photo comparison unavailable or zero visual overlap")
        if float(match_components.get("location", 1.0)) < 0.6:
            missing.append("loss and found locations do not directly match")
            prompts.append("Clarify the exact area or route where you last had the item.")
        if float(match_components.get("time", 1.0)) < 0.5:
            missing.append("wide or unusual time gap between reported loss and find")
            prompts.append("Confirm approximately what time and date you last had the item.")

    for c in contradictions:
        prompts.append(f"Clarify noted discrepancy: {c}.")

    if GENERIC_EVIDENCE_PROMPT not in prompts:
        prompts.append(GENERIC_EVIDENCE_PROMPT)

    # Deduplicate prompts preserving order, max 6 focused prompts
    dedup_prompts = list(dict.fromkeys(prompts))[:6]

    # Rank finder-authored private verification checks by diagnostic information gain
    ranked_questions: list[dict] = []
    for idx, c in enumerate(private_checks):
        diag_score, reasons = _score_question_diagnostic_value(c["question"], stmt_tokens, gap_tokens)
        ranked_questions.append({
            "private_evidence_id": c["private_evidence_id"],
            "question": c["question"],
            "diagnostic_score": diag_score,
            "diagnostic_reasons": reasons,
            "_orig_idx": idx,
        })
    ranked_questions.sort(key=lambda item: (-item["diagnostic_score"], item["_orig_idx"]))
    for q in ranked_questions:
        q.pop("_orig_idx", None)

    if ranked_questions:
        missing.append(f"{len(ranked_questions)} private verification question(s) must be answered")

    completeness = round(covered_dims / expected_dims, 4) if expected_dims else (1.0 if stmt_tokens else 0.0)

    return {
        "matching_attributes": matched,
        "missing_evidence": list(dict.fromkeys(missing)),
        "contradictions": contradictions,
        "questions": ranked_questions,
        "prompts": dedup_prompts,
        "evidence_completeness": completeness,
    }
