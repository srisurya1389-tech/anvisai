import secrets

from intelligence.evidence import build_token_hashes, question_is_safe

from ..models import PrivateEvidence
from ..timeutil import utcnow


def add_private_evidence(db, report_id: int, question: str, answer: str, secret: str) -> PrivateEvidence:
    """Raises ValueError with a user-facing reason if the pair is unsafe or empty."""
    question, answer = question.strip(), answer.strip()
    ok, reason = question_is_safe(question, answer)
    if not ok:
        raise ValueError(reason)
    salt = secrets.token_hex(16)
    hashes = build_token_hashes(answer, salt, secret)
    if not hashes:
        raise ValueError("the private answer needs at least one meaningful word")
    item = PrivateEvidence(report_id=report_id, question_text=question, salt=salt,
                           token_hashes=hashes, created_at=utcnow())
    db.add(item)
    return item
