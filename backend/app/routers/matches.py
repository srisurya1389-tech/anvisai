"""Match detail, claim submission and authorised media serving."""
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import Match, MediaFile, Report, User
from ..ratelimit import limiter
from ..schemas import ClaimIn
from ..serializers import claim_out, match_out
from ..services.authz import can_view_report, is_lost_owner
from ..services.claims import ClaimStateError, open_claim
from ..services.media import read_media_bytes
from ..services.runtime import get_runtime

router = APIRouter(tags=["matches"])


@router.get("/matches/{match_id}")
def get_match(match_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    match = db.get(Match, match_id)
    lost = db.get(Report, match.lost_report_id) if match else None
    if match is None or lost is None or not (is_lost_owner(user, lost) or user.role == "admin"):
        raise HTTPException(404, "Match not found")
    return match_out(db, match)


@router.post("/matches/{match_id}/claims", status_code=201)
def submit_claim(match_id: int, body: ClaimIn, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    limiter.hit(f"claim:{user.id}", 10)
    match = db.get(Match, match_id)
    lost = db.get(Report, match.lost_report_id) if match else None
    if match is None or lost is None or not is_lost_owner(user, lost):
        raise HTTPException(404, "Match not found")
    if lost.status != "open":
        raise HTTPException(409, "This lost report is not active")
    try:
        claim = open_claim(db, match, user.id, body.statement.strip(), get_runtime())
    except ClaimStateError as exc:
        raise HTTPException(409, str(exc))
    return claim_out(db, claim, user)


@router.get("/media/{media_id}")
def get_media(media_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    media = db.get(MediaFile, media_id)
    report = db.get(Report, media.report_id) if media else None
    if report is None or not can_view_report(user, report):
        raise HTTPException(404, "Image not found")
    if report.report_type == "lost" and user.role != "admin" and report.reporter_id != user.id:
        raise HTTPException(404, "Image not found")
    data = read_media_bytes(media)
    if data is None:
        raise HTTPException(404, "Image not found")
    return Response(
        content=data,
        media_type=media.content_type,
        headers={"Cache-Control": "private, max-age=300", "Content-Disposition": "inline"},
    )
