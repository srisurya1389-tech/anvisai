"""Administrator endpoints. Every route requires role=admin, checked against the database."""
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from intelligence.checkpoints import list_checkpoints

from ..cache import cache
from ..config import get_settings
from ..db import get_db
from ..deps import require_roles
from ..models import AgentEvent, AuditLog, Claim, Match, RecoveryCode, Report, User, VerificationCheck
from ..schemas import AdminReportStatusIn, AdminUserUpdateIn, DecisionIn, TrainModelIn
from ..serializers import claim_out, claims_out, report_out, reports_out
from ..services.audit import audit
from ..services.claims import ClaimStateError, decide_claim
from ..services.runtime import get_runtime, reset_runtime

router = APIRouter(prefix="/admin", tags=["admin"])
admin_only = require_roles("admin")


@router.get("/dashboard")
def dashboard(admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    def count(stmt):
        return db.scalar(stmt) or 0

    return {
        "pending_report_reviews": count(select(func.count(Report.id)).where(Report.status == "pending_review")),
        "open_found_items": count(select(func.count(Report.id)).where(Report.report_type == "found",
                                                                      Report.status == "open")),
        "claims_awaiting_decision": count(select(func.count(Claim.id)).where(
            Claim.status.in_(("awaiting_admin_review", "escalated")))),
        "escalated_claims": count(select(func.count(Claim.id)).where(Claim.status == "escalated")),
        "claims_investigating": count(select(func.count(Claim.id)).where(Claim.status == "investigating")),
        "recovered_items": count(select(func.count(Claim.id)).where(Claim.status == "recovered")),
        "total_users": count(select(func.count(User.id))),
        "scoring_mode": get_runtime().status["scoring"]["mode"],
    }


@router.get("/reports")
def review_queue(
    status: str | None = "pending_review",
    report_type: str | None = None,
    q: str | None = None,
    admin: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    stmt = select(Report)
    if status and status != "all":
        stmt = stmt.where(Report.status == status)
    if report_type and report_type != "all":
        stmt = stmt.where(Report.report_type == report_type)
    if q:
        esc = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        like = f"%{esc}%"
        stmt = stmt.where(
            or_(
                Report.title.ilike(like, escape="\\"),
                Report.description.ilike(like, escape="\\"),
                Report.location_text.ilike(like, escape="\\"),
            )
        )
    rows = db.scalars(stmt.order_by(Report.id.desc()).limit(200)).all()
    return reports_out(db, rows, admin)


@router.post("/reports/{report_id}/review")
def review_report(report_id: int, body: DecisionIn, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(404, "Report not found")
    if report.status != "pending_review":
        raise HTTPException(409, "Only pending reports can be reviewed")
    if body.decision == "reject" and len(body.note.strip()) < 5:
        raise HTTPException(422, "A reason is required when rejecting a report")
    from ..timeutil import utcnow
    report.status = "open" if body.decision == "approve" else "rejected"
    report.reviewed_by, report.reviewed_at, report.review_note = admin.id, utcnow(), body.note
    audit(db, admin.id, f"report.{body.decision}", "report", report.id, {"note": body.note})
    db.commit()
    return report_out(db, report, admin)


@router.post("/reports/{report_id}/status")
def set_report_status(
    report_id: int,
    body: AdminReportStatusIn,
    admin: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(404, "Report not found")
    from ..timeutil import utcnow

    report.status = body.status
    report.reviewed_by = admin.id
    report.reviewed_at = utcnow()
    if body.note.strip():
        report.review_note = body.note.strip()
    audit(db, admin.id, "report.status_updated", "report", report.id, {"status": body.status, "note": body.note})
    db.commit()
    return report_out(db, report, admin)


@router.get("/users")
def list_users(admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(User).order_by(User.id.desc()).limit(200)).all()
    return [
        {
            "id": u.id,
            "email": u.email,
            "full_name": u.full_name,
            "role": u.role,
            "is_active": u.is_active,
            "created_at": u.created_at.isoformat(),
        }
        for u in rows
    ]


@router.patch("/users/{user_id}")
def update_user_status(
    user_id: int,
    body: AdminUserUpdateIn,
    admin: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    if user_id == admin.id and not body.is_active:
        raise HTTPException(400, "Cannot deactivate your own administrator account")
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(404, "User not found")
    target.is_active = body.is_active
    audit(db, admin.id, "user.status_updated", "user", target.id, {"is_active": body.is_active})
    db.commit()
    return {"id": target.id, "is_active": target.is_active}


@router.get("/claims")
def claims_queue(status: str | None = None, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    stmt = select(Claim).order_by(Claim.id.desc())
    if status and status != "all":
        stmt = stmt.where(Claim.status == status)
    return claims_out(db, db.scalars(stmt.limit(200)).all(), admin)


@router.get("/claims/{claim_id}")
def claim_detail(claim_id: int, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise HTTPException(404, "Claim not found")
    return claim_out(db, claim, admin)


@router.post("/claims/{claim_id}/decision")
def decide(claim_id: int, body: DecisionIn, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise HTTPException(404, "Claim not found")
    if body.decision == "reject" and len(body.note.strip()) < 5:
        raise HTTPException(422, "A reason is required when rejecting a claim")
    try:
        code, pickup = decide_claim(db, claim, admin.id, body.decision, body.note.strip())
    except ClaimStateError as exc:
        db.rollback()
        raise HTTPException(409, str(exc))
    db.refresh(claim)
    result = claim_out(db, claim, admin)
    if code:
        # Shown exactly once. Only a keyed hash is stored.
        result["recovery_code"] = code
        result["pickup_guidance"] = pickup
    return result


@router.get("/audit")
def audit_log(limit: int = Query(200, ge=1, le=500), admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)).all()
    return [{"id": a.id, "actor_id": a.actor_id, "action": a.action, "entity": a.entity,
             "entity_id": a.entity_id, "detail": a.detail, "created_at": a.created_at.isoformat()} for a in rows]


@router.get("/agent-events")
def agent_events(limit: int = Query(200, ge=1, le=500), admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(AgentEvent).order_by(AgentEvent.id.desc()).limit(limit)).all()
    return [{"id": e.id, "agent": e.agent, "action": e.action, "detail": e.detail, "claim_id": e.claim_id,
             "match_id": e.match_id, "created_at": e.created_at.isoformat()} for e in rows]


@router.get("/models/checkpoints")
def checkpoints(admin: User = Depends(admin_only)):
    return {"checkpoints": list_checkpoints(get_settings().checkpoints_dir)}


@router.post("/models/train-fusion")
def train_fusion(body: TrainModelIn, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    from intelligence.training import build_synthetic_benchmark, train_fusion_model

    s = get_settings()
    ckpt = Path(s.checkpoints_dir) / "fusion_latest.pt"
    samples = build_synthetic_benchmark(n_queries=body.n_queries)
    res = train_fusion_model(samples, ckpt, provenance="synthetic_benchmark", epochs=body.epochs)
    audit(db, admin.id, "model.train_fusion", "checkpoint", ckpt.name, res["metadata"]["validation_metrics"])
    db.commit()
    cache.delete("system:model_status")
    reset_runtime()
    return res


@router.post("/models/train-gnn")
def train_gnn(body: TrainModelIn, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    from intelligence.training import train_synthetic_gnn

    s = get_settings()
    ckpt = Path(s.checkpoints_dir) / "gnn_latest.pt"
    res = train_synthetic_gnn(ckpt, epochs=body.epochs)
    audit(db, admin.id, "model.train_gnn", "checkpoint", ckpt.name, res["metadata"]["validation_metrics"])
    db.commit()
    cache.delete("system:model_status")
    reset_runtime()
    return res


@router.get("/evaluation")
def evaluation(admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    """Counts observed on this deployment's own data plus checkpoint validation metrics."""
    def grouped(model, column):
        return {k: v for k, v in db.execute(select(column, func.count()).group_by(column)).all()}

    graded = db.scalar(select(func.count(VerificationCheck.id)).where(VerificationCheck.result.isnot(None))) or 0
    passed = db.scalar(select(func.count(VerificationCheck.id)).where(VerificationCheck.result == "pass")) or 0
    return {
        "note": "Observed counts on this deployment's data. Checkpoint metrics carry explicit dataset provenance.",
        "reports_by_type": grouped(Report, Report.report_type),
        "reports_by_status": grouped(Report, Report.status),
        "matches_by_scoring_source": grouped(Match, Match.scoring_source),
        "claims_by_status": grouped(Claim, Claim.status),
        "verification_checks_graded": graded,
        "verification_pass_fraction_observed": round(passed / graded, 4) if graded else None,
        "recovery_codes_issued": db.scalar(select(func.count(RecoveryCode.id))) or 0,
        "recovery_codes_used": db.scalar(select(func.count(RecoveryCode.id)).where(RecoveryCode.used_at.isnot(None))) or 0,
        "agent_events_by_agent": grouped(AgentEvent, AgentEvent.agent),
        "model_status": get_runtime().status,
    }
