from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import Claim, Match, Report, User
from ..ratelimit import limiter
from ..schemas import AnswersIn
from ..serializers import claim_out, claims_out, timeline_out
from ..services.claims import ClaimStateError, submit_answers
from ..services.runtime import get_runtime

router = APIRouter(prefix="/claims", tags=["claims"])


def _visible_claim(db: Session, claim_id: int, user: User, *, allow_finder: bool = False) -> Claim:
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise HTTPException(404, "Claim not found")
    if claim.claimant_id == user.id or user.role == "admin":
        return claim
    if allow_finder and user.role == "finder":
        match = db.get(Match, claim.match_id)
        found = db.get(Report, match.found_report_id) if match else None
        if found and found.reporter_id == user.id:
            return claim
    raise HTTPException(404, "Claim not found")


@router.get("")
def my_claims(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role == "finder":
        rows = db.scalars(
            select(Claim)
            .join(Match, Claim.match_id == Match.id)
            .join(Report, Match.found_report_id == Report.id)
            .where(Report.reporter_id == user.id)
            .order_by(Claim.id.desc())
        ).all()
        return claims_out(db, rows, user)
    rows = db.scalars(select(Claim).where(Claim.claimant_id == user.id).order_by(Claim.id.desc())).all()
    return claims_out(db, rows, user)


@router.get("/{claim_id}")
def get_claim(claim_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return claim_out(db, _visible_claim(db, claim_id, user, allow_finder=True), user)


@router.post("/{claim_id}/answers")
def answer_verification(claim_id: int, body: AnswersIn, user: User = Depends(get_current_user),
                        db: Session = Depends(get_db)):
    claim = _visible_claim(db, claim_id, user)
    if claim.claimant_id != user.id:
        raise HTTPException(403, "Only the claimant can answer verification questions")
    limiter.hit(f"answers:{user.id}", 10)
    try:
        answers = {int(k): v.strip() for k, v in body.answers.items()}
    except ValueError:
        raise HTTPException(422, "Invalid check identifier")
    if any(not v or len(v) > 300 for v in answers.values()):
        raise HTTPException(422, "Each answer must be 1-300 characters")
    from ..models import Investigation, VerificationCheck

    inv = db.scalar(select(Investigation).where(Investigation.claim_id == claim.id))
    valid_ids = {
        c.id for c in db.scalars(select(VerificationCheck).where(VerificationCheck.investigation_id == inv.id)).all()
    } if inv else set()
    if set(answers) - valid_ids:
        raise HTTPException(422, "Unexpected verification check identifier")
    try:
        submit_answers(db, claim, answers, get_runtime())
    except ClaimStateError as exc:
        raise HTTPException(409, str(exc))
    db.refresh(claim)
    return claim_out(db, claim, user)


@router.get("/{claim_id}/timeline")
def claim_timeline(claim_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    claim = _visible_claim(db, claim_id, user)
    return timeline_out(db, claim.id, user)
