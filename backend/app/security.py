import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from .config import get_settings
from .timeutil import utcnow

JWT_ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(12)).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:
        return False


def create_access_token(user_id: int, role: str) -> str:
    s = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "jti": secrets.token_hex(8),
        "iat": now,
        "exp": now + timedelta(minutes=s.access_token_minutes),
    }
    return jwt.encode(payload, s.secret_key, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    payload = jwt.decode(
        token,
        get_settings().secret_key,
        algorithms=[JWT_ALGORITHM],
        leeway=30,
        options={"require": ["sub", "exp", "iat"]},
    )
    if payload.get("type") not in (None, "access"):
        raise jwt.InvalidTokenError("Unexpected token type")
    return payload


def generate_recovery_code() -> str:
    """Two groups of six hex characters (48 bits), e.g. 'A1B2C3-D4E5F6'."""
    return f"{secrets.token_hex(3).upper()}-{secrets.token_hex(3).upper()}"


def fingerprint_code(code: str) -> str:
    """Keyed hash of a recovery code, insensitive to case, spaces and hyphens."""
    normalised = re.sub(r"[^A-Z0-9]", "", (code or "").upper())
    return hmac.new(get_settings().secret_key.encode(), normalised.encode(), hashlib.sha256).hexdigest()
