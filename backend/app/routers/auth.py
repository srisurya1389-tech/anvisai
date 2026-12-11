from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..deps import get_current_user
from ..models import User
from ..ratelimit import client_ip, limiter
from ..schemas import LoginIn, RegisterIn, TokenOut
from ..security import create_access_token, hash_password, verify_password
from ..services.audit import audit

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenOut, status_code=201)
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    limiter.hit(f"register:{client_ip(request)}", get_settings().rate_limit_per_minute)
    if db.scalar(select(User).where(func.lower(User.email) == body.email)):
        raise HTTPException(409, "An account with this email already exists")
    user = User(email=body.email, full_name=body.full_name,
                password_hash=hash_password(body.password), role=body.role)
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists")
    audit(db, user.id, "auth.register", "user", user.id, {"role": user.role})
    db.commit()
    return TokenOut(access_token=create_access_token(user.id, user.role), role=user.role)


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    limit = get_settings().rate_limit_per_minute
    limiter.hit(f"login:{client_ip(request)}", limit)
    limiter.hit(f"login-acct:{body.email}", limit)
    user = db.scalar(select(User).where(func.lower(User.email) == body.email))
    if user is None or not user.is_active or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Incorrect email or password")
    audit(db, user.id, "auth.login", "user", user.id)
    db.commit()
    return TokenOut(access_token=create_access_token(user.id, user.role), role=user.role)


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role}


@router.post("/refresh", response_model=TokenOut)
def refresh_token(user: User = Depends(get_current_user)):
    """Issue a fresh access token for an active authenticated session."""
    return TokenOut(access_token=create_access_token(user.id, user.role), role=user.role)
