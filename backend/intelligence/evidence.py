"""Private evidence handling: keyed token hashing, scoring and question safety.

Finder answers are never stored in plaintext. Each answer is reduced to
HMAC-SHA256 digests of its meaningful tokens, salted per record and keyed with
the server secret. Claimant answers are digested the same way and compared.
This is a heuristic overlap check for staff triage, not proof of ownership.
"""
from __future__ import annotations

import hashlib
import hmac
import re

from .text import STOPWORDS

MIN_PASS = 0.75


def evidence_tokens(text: str) -> list[str]:
    out: set[str] = set()
    for word in re.findall(r"[a-z0-9]+", (text or "").lower()):
        if word in STOPWORDS:
            continue
        if len(word) > 4 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
            word = word[:-1]
        if len(word) >= 3 or (word.isdigit() and len(word) >= 2):
            out.add(word)
    return sorted(out)


def _digest(token: str, salt: str, secret: str) -> str:
    return hmac.new(secret.encode(), f"{salt}:{token}".encode(), hashlib.sha256).hexdigest()


def build_token_hashes(answer: str, salt: str, secret: str) -> list[str]:
    return [_digest(t, salt, secret) for t in evidence_tokens(answer)]


def score_answer(answer: str, stored_hashes: list[str], salt: str, secret: str) -> tuple[float, int, int]:
    """Return (F1 of precision and recall over tokens, matched count, claimant token count).

    Precision = matched / claimant tokens; recall = matched / stored tokens.
    F1 stops a claimant passing by submitting only a subset of the finder's words.
    """
    tokens = evidence_tokens(answer)
    stored = set(stored_hashes)
    if not tokens or not stored:
        return 0.0, 0, len(tokens)
    matched = sum(1 for t in tokens if _digest(t, salt, secret) in stored)
    if matched == 0:
        return 0.0, 0, len(tokens)
    precision = matched / len(tokens)
    recall = matched / len(stored)
    f1 = 2 * precision * recall / (precision + recall)
    return round(f1, 4), matched, len(tokens)


def question_is_safe(question: str, answer: str) -> tuple[bool, str]:
    """A verification question must not give the private answer away."""
    q = (question or "").strip()
    a = (answer or "").strip()
    if len(q) < 8:
        return False, "question is too short"
    if not a:
        return False, "answer is empty"
    if a.lower() in q.lower():
        return False, "question must not contain the private answer"
    q_tokens = set(re.findall(r"[a-z0-9]+", q.lower()))
    if set(evidence_tokens(a)) & q_tokens:
        return False, "question must not contain words from the private answer"
    return True, "ok"
