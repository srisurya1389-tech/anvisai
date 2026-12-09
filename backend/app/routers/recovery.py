from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..deps import get_current_user
from ..models import Claim, Match, Report, User
from ..ratelimit import limiter
from ..schemas import ConfirmIn
from ..serializers import claim_out
from ..services.recovery import RecoveryError, confirm_recovery

router = APIRouter(prefix="/recoveries", tags=["recovery"])


@router.post("/confirm")
def confirm(body: ConfirmIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Staff (admin) or the finder of the matched item confirm physical pickup with the one-time code."""
    limiter.hit(f"recovery:{user.id}", get_settings().rate_limit_per_minute)
    claim = db.get(Claim, body.claim_id)
    if claim is None:
        raise HTTPException(404, "Claim not found")
    match = db.get(Match, claim.match_id)
    found = db.get(Report, match.found_report_id)
    if not (user.role == "admin" or (found.reporter_id == user.id and user.role == "finder")):
        raise HTTPException(403, "Only staff or the item's finder can confirm pickup")
    if claim.status != "approved":
        raise HTTPException(409, "Only approved claims can be recovered")
    try:
        confirm_recovery(db, claim, body.code, user.id)
    except RecoveryError as exc:
        raise HTTPException(400, str(exc))
    db.refresh(claim)
    return claim_out(db, claim, user)
