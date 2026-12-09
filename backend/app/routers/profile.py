"""User profile management routes."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import Claim, Notification, Report, User
from ..schemas import PasswordChangeIn, ProfileUpdateIn
from ..security import hash_password, verify_password
from ..services.audit import audit

router = APIRouter(prefix="/profile", tags=["profile"])


def _profile_payload(db: Session, user: User) -> dict:
    report_count = db.scalar(select(func.count(Report.id)).where(Report.reporter_id == user.id)) or 0
    claim_count = db.scalar(select(func.count(Claim.id)).where(Claim.claimant_id == user.id)) or 0
    unread_notifications = db.scalar(
        select(func.count(Notification.id)).where(Notification.user_id == user.id, Notification.is_read.is_(False))
    ) or 0
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "is_active": user.is_active,
        "created_at": user.created_at.isoformat(),
        "report_count": report_count,
        "claim_count": claim_count,
        "unread_notifications": unread_notifications,
    }


@router.get("")
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _profile_payload(db, user)


@router.patch("")
def update_profile(body: ProfileUpdateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user.full_name = body.full_name.strip()
    if body.email is not None and body.email != user.email:
        exists = db.scalar(select(User).where(User.email == body.email, User.id != user.id))
        if exists:
            raise HTTPException(409, "An account with this email already exists")
        user.email = body.email
    audit(db, user.id, "profile.updated", "user", user.id, {"full_name": user.full_name})
    db.commit()
    db.refresh(user)
    return _profile_payload(db, user)


@router.post("/password")
def change_password(body: PasswordChangeIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    user.password_hash = hash_password(body.new_password)
    audit(db, user.id, "profile.password_changed", "user", user.id, {})
    db.commit()
    return {"ok": True}
