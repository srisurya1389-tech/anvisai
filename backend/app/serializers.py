"""Response shapes. Each serializer decides what a given viewer may see.

Private evidence content is never serialised. Claimants see verification
questions and whether each has been answered, never grades or token data.
"""
from sqlalchemy import func, select

from .models import (
    AgentEvent,
    Claim,
    Investigation,
    ItemFeature,
    Location,
    Match,
    MediaFile,
    PrivateEvidence,
    RecoveryCode,
    Report,
    User,
    VerificationCheck,
)


def _media_items(db, report_id: int) -> list[dict]:
    rows = db.scalars(select(MediaFile).where(MediaFile.report_id == report_id).order_by(MediaFile.id)).all()
    return [
        {
            "id": m.id,
            "url": f"/api/media/{m.id}",
            "content_type": m.content_type,
            "size_bytes": m.size_bytes,
            "storage_backend": m.storage_backend,
        }
        for m in rows
    ]


def _media_urls(db, report_id: int) -> list[str]:
    ids = db.scalars(select(MediaFile.id).where(MediaFile.report_id == report_id).order_by(MediaFile.id)).all()
    return [f"/api/media/{i}" for i in ids]


def _active_claim_for_found(db, found_report_id: int) -> Claim | None:
    return db.scalar(
        select(Claim)
        .join(Match, Claim.match_id == Match.id)
        .where(Match.found_report_id == found_report_id, Claim.status != "rejected")
        .order_by(Claim.id.desc())
    )


def report_out(db, r: Report, viewer: User) -> dict:
    loc = db.get(Location, r.location_id) if r.location_id else None
    media = _media_items(db, r.id)
    features = db.scalars(
        select(ItemFeature).where(ItemFeature.report_id == r.id).order_by(ItemFeature.id)
    ).all()
    public_features = [{"key": f.key, "value": f.value} for f in features if f.is_public or r.reporter_id == viewer.id or viewer.role == "admin"]
    d = {
        "id": r.id, "report_type": r.report_type, "title": r.title, "description": r.description,
        "category": r.category, "color": r.color or "", "brand": r.brand or "",
        "distinctive_marks": r.distinctive_marks or "", "location": r.location_text,
        "zone": loc.zone if loc else "", "occurred_at": r.occurred_at.isoformat(),
        "status": r.status, "created_at": r.created_at.isoformat(),
        "media_urls": [m["url"] for m in media],
        "media": media,
        "features": public_features,
        "is_owner": r.reporter_id == viewer.id,
    }
    if r.reporter_id == viewer.id or viewer.role == "admin":
        d["review_note"] = r.review_note or ""
    if r.report_type == "found" and (r.reporter_id == viewer.id or viewer.role == "admin"):
        d["private_evidence_count"] = db.scalar(
            select(func.count(PrivateEvidence.id)).where(PrivateEvidence.report_id == r.id)) or 0
        active_claim = _active_claim_for_found(db, r.id)
        d["active_claim_id"] = active_claim.id if active_claim else None
        d["active_claim_status"] = active_claim.status if active_claim else None
    if viewer.role == "admin":
        reporter = db.get(User, r.reporter_id)
        d["reporter_email"] = reporter.email if reporter else ""
        d["reporter_name"] = reporter.full_name if reporter else ""
    return d


def match_out(db, m: Match) -> dict:
    found = db.get(Report, m.found_report_id)
    claim = db.scalar(select(Claim).where(Claim.match_id == m.id).order_by(Claim.id.desc()))
    return {
        "id": m.id, "score": m.score, "status": m.status, "components": m.components,
        "contradictions": m.contradictions, "explanation": m.explanation,
        "scoring_source": m.scoring_source, "visual_source": m.visual_source,
        "claim_id": claim.id if claim else None, "claim_status": claim.status if claim else None,
        "found_item": {
            "id": found.id, "title": found.title, "description": found.description,
            "category": found.category, "color": found.color or "",
            "brand": found.brand or "", "distinctive_marks": found.distinctive_marks or "",
            "location": found.location_text, "found_at": found.occurred_at.isoformat(),
            "media_urls": _media_urls(db, found.id), "status": found.status,
        },
        "disclaimer": "Similarity is a triage signal only. Ownership is verified by staff, never by a model.",
    }


def claim_out(db, c: Claim, viewer: User) -> dict:
    match = db.get(Match, c.match_id)
    found = db.get(Report, match.found_report_id)
    inv = db.scalar(select(Investigation).where(Investigation.claim_id == c.id))
    checks = db.scalars(select(VerificationCheck).where(VerificationCheck.investigation_id == inv.id)
                        .order_by(VerificationCheck.id)).all() if inv else []
    is_admin = viewer.role == "admin"
    is_claimant = c.claimant_id == viewer.id
    is_finder = found.reporter_id == viewer.id and viewer.role == "finder"

    out = {
        "id": c.id,
        "status": c.status,
        "created_at": c.created_at.isoformat(),
        "item_title": found.title,
        "found_report_id": found.id,
        "match_id": match.id,
        "recovery_code_issued": (db.scalar(select(func.count(RecoveryCode.id)).where(
            RecoveryCode.claim_id == c.id, RecoveryCode.used_at.is_(None))) or 0) > 0,
        "prompts": inv.prompts if (inv and (is_claimant or is_admin)) else [],
        "questions": [
            {"check_id": ch.id, "question": ch.question_text, "answered": ch.status == "answered"}
            for ch in checks
        ] if (is_claimant or is_admin) else [],
        "is_finder_view": bool(is_finder and not is_admin and not is_claimant),
    }
    if is_admin:
        out.update({
            "statement": c.statement, "claimant_id": c.claimant_id,
            "reviewer_note": c.reviewer_note or "",
            "triage_confidence": inv.triage_confidence if inv else None,
            "matching_attributes": inv.matching_attributes if inv else [],
            "missing_evidence": inv.missing_evidence if inv else [],
            "contradictions": inv.contradictions if inv else [],
            "critic_flags": inv.critic_flags if inv else [],
            "checks": [{"check_id": ch.id, "result": ch.result, "score": ch.score} for ch in checks],
            "match_score": match.score, "match_explanation": match.explanation,
        })
    return out


def timeline_out(db, claim_id: int, viewer: User) -> list[dict]:
    q = select(AgentEvent).where(AgentEvent.claim_id == claim_id).order_by(AgentEvent.id)
    if viewer.role != "admin":
        q = q.where(AgentEvent.visibility == "claimant")
    rows = db.scalars(q).all()
    out = []
    for e in rows:
        item = {"id": e.id, "agent": e.agent, "action": e.action, "created_at": e.created_at.isoformat(),
                "visibility": e.visibility}
        item["detail"] = e.detail if viewer.role == "admin" else {"message": e.detail.get("message", "")}
        out.append(item)
    return out
