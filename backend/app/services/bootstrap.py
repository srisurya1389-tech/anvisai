from sqlalchemy import select

from ..config import get_settings
from ..models import User
from ..security import hash_password
from .audit import audit


def bootstrap_admin(db) -> None:
    """Create the first administrator from ADMIN_EMAIL / ADMIN_PASSWORD if none exists."""
    s = get_settings()
    if not s.admin_email or not s.admin_password:
        return
    if len(s.admin_password) < 10:
        raise RuntimeError("ADMIN_PASSWORD must be at least 10 characters")
    if db.scalar(select(User).where(User.email == s.admin_email.lower())):
        return
    admin = User(email=s.admin_email.lower(), full_name="Administrator",
                 password_hash=hash_password(s.admin_password), role="admin")
    db.add(admin)
    db.flush()
    audit(db, admin.id, "bootstrap.admin_created", "user", admin.id)
    db.commit()
