import hmac
from datetime import timedelta

from sqlalchemy import desc, select

from ..config import get_settings
from ..models import Claim, Match, RecoveryCode, Report
from ..security import fingerprint_code, generate_recovery_code
from ..timeutil import utcnow
from .audit import audit, notify


class RecoveryError(ValueError):
    pass


def issue_recovery_code(db, claim: Claim, issuer_id: int) -> str:
    """Returns the plaintext code ONCE. Only its keyed hash is stored."""
    s = get_settings()
    now = utcnow()
    for old in db.scalars(select(RecoveryCode).where(RecoveryCode.claim_id == claim.id,
                                                     RecoveryCode.used_at.is_(None))).all():
        old.expires_at = now  # revoke earlier unused codes
    code = generate_recovery_code()
    db.add(RecoveryCode(claim_id=claim.id, code_hash=fingerprint_code(code),
                        expires_at=now + timedelta(hours=s.recovery_code_ttl_hours),
                        attempts=0, issued_by=issuer_id, created_at=now))
    return code


def confirm_recovery(db, claim: Claim, code: str, actor_id: int) -> None:
    s = get_settings()
    now = utcnow()
    rc = db.scalar(select(RecoveryCode).where(RecoveryCode.claim_id == claim.id,
                                              RecoveryCode.used_at.is_(None))
                   .order_by(desc(RecoveryCode.id)))
    if rc is None:
        raise RecoveryError("no active recovery code for this claim")
    if rc.expires_at < now:
        raise RecoveryError("recovery code has expired; ask staff to issue a new one")
    if rc.attempts >= s.recovery_max_attempts:
        raise RecoveryError("too many failed attempts; staff must issue a new code")
    if not hmac.compare_digest(rc.code_hash, fingerprint_code(code)):
        rc.attempts += 1
        audit(db, actor_id, "recovery.failed_attempt", "claim", claim.id, {"attempts": rc.attempts})
        db.commit()
        raise RecoveryError("invalid recovery code")
    rc.used_at = now
    claim.status = "recovered"
    match = db.get(Match, claim.match_id)
    if match:
        match.status = "claimed"
        for rid in (match.lost_report_id, match.found_report_id):
            report = db.get(Report, rid)
            if report:
                report.status = "recovered"
    notify(db, claim.claimant_id, "Your item has been recovered. Thank you for using ANVIS AI.", "/app/reports")
    audit(db, actor_id, "recovery.confirmed", "claim", claim.id, {})
    db.commit()
