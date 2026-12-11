import json
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from intelligence.features import CATEGORIES

from ..config import get_settings
from ..db import get_db
from ..deps import get_current_user
from ..models import Location, Match, MediaFile, PrivateEvidence, Report, User, VerificationCheck
from ..ratelimit import limiter
from ..schemas import PrivateEvidenceIn, ReportUpdateIn
from ..serializers import match_out, matches_out, report_out, reports_out
from ..services.audit import audit
from ..services.authz import can_view_report, is_finder_of, is_lost_owner
from ..services.evidence import add_private_evidence
from ..services.matching import ensure_graph_links, persist_item_features, run_matching
from ..services.media import delete_media_object, read_upload, store_media
from ..services.runtime import get_runtime
from ..timeutil import to_naive_utc, utcnow

router = APIRouter(prefix="/reports", tags=["reports"])


def _location(db: Session, name: str, zone: str) -> Location:
    loc = db.scalar(select(Location).where(func.lower(Location.name) == name.lower()))
    if loc is None:
        loc = Location(name=name, zone=zone)
        db.add(loc)
        db.flush()
    elif zone and not loc.zone:
        loc.zone = zone
    return loc


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


@router.post("", status_code=201)
def create_report(
    report_type: Literal["lost", "found"] = Form(...),
    title: str = Form(..., min_length=3, max_length=160),
    description: str = Form(..., min_length=10, max_length=2000),
    category: str = Form(...),
    color: str = Form("", max_length=40),
    brand: str = Form("", max_length=60),
    distinctive_marks: str = Form("", max_length=600),
    location_name: str = Form(..., min_length=2, max_length=160),
    zone: str = Form("", max_length=80),
    occurred_at: datetime = Form(...),
    private_evidence: str = Form("[]", max_length=4000),
    files: list[UploadFile] = File(default=[]),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = get_settings()
    limiter.hit(f"report:{user.id}", s.rate_limit_per_minute)
    if report_type == "lost" and user.role != "owner":
        raise HTTPException(403, "Only item owners can report lost items")
    if report_type == "found" and user.role != "finder":
        raise HTTPException(403, "Only finders can report found items")
    if not title.strip() or len(title.strip()) < 3:
        raise HTTPException(422, "Title must be at least 3 characters")
    if not description.strip() or len(description.strip()) < 10:
        raise HTTPException(422, "Description must be at least 10 characters")
    if not location_name.strip() or len(location_name.strip()) < 2:
        raise HTTPException(422, "Location must be at least 2 characters")
    if category not in CATEGORIES:
        raise HTTPException(422, "Unknown category")
    if len(files) > s.max_uploads_per_report:
        raise HTTPException(422, f"At most {s.max_uploads_per_report} photos per report")
    try:
        evidence_items = json.loads(private_evidence or "[]")
        if not isinstance(evidence_items, list):
            raise ValueError
        evidence = [PrivateEvidenceIn(**e) for e in evidence_items]
    except (ValueError, TypeError, ValidationError):
        raise HTTPException(422, "private_evidence must be a list of {question, answer}")
    if evidence and report_type != "found":
        raise HTTPException(422, "Private verification questions are only available for found items")
    if len(evidence) > 5:
        raise HTTPException(422, "At most 5 private verification questions")

    uploads = [read_upload(f) for f in files if f.filename]
    occurred = to_naive_utc(occurred_at)
    if occurred > utcnow() + timedelta(minutes=5):
        raise HTTPException(422, "occurred_at cannot be in the future")

    loc = _location(db, location_name.strip(), zone.strip())
    report = Report(reporter_id=user.id, report_type=report_type, title=title.strip(),
                    description=description.strip(), category=category, color=color.strip() or None,
                    brand=brand.strip() or None, distinctive_marks=distinctive_marks.strip() or None,
                    location_id=loc.id, location_text=location_name.strip(), occurred_at=occurred,
                    status="pending_review", created_at=utcnow())
    db.add(report)
    db.flush()
    try:
        for e in evidence:
            add_private_evidence(db, report.id, e.question, e.answer, get_runtime().secret)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(422, f"Private verification question rejected: {exc}")
    stored_media: list[MediaFile] = []
    try:
        for data, ctype in uploads:
            stored_media.append(store_media(db, report.id, data, ctype))
        persist_item_features(db, report)
        ensure_graph_links(db, report)
        audit(db, user.id, "report.created", "report", report.id, {"type": report_type})
        db.commit()
    except Exception:
        db.rollback()
        for m in stored_media:
            delete_media_object(m)
        raise
    db.refresh(report)
    return report_out(db, report, user)


@router.get("")
def browse_found(
    q: str | None = None,
    category: str | None = None,
    location: str | None = None,
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Search open found items (the only public listing)."""
    stmt = select(Report).where(Report.report_type == "found", Report.status == "open")
    if q:
        like = f"%{_escape_like(q.strip())}%"
        stmt = stmt.where(or_(Report.title.ilike(like, escape="\\"), Report.description.ilike(like, escape="\\"),
                              Report.color.ilike(like, escape="\\"), Report.brand.ilike(like, escape="\\")))
    if category:
        if category not in CATEGORIES:
            raise HTTPException(422, "Unknown category")
        stmt = stmt.where(Report.category == category)
    if location:
        stmt = stmt.where(Report.location_text.ilike(f"%{_escape_like(location.strip())}%", escape="\\"))
    rows = db.scalars(stmt.order_by(Report.id.desc()).offset(offset).limit(limit)).all()
    return reports_out(db, rows, user)


@router.get("/mine")
def my_reports(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Report).where(Report.reporter_id == user.id).order_by(Report.id.desc())).all()
    return reports_out(db, rows, user)


@router.get("/{report_id}")
def get_report(report_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    report = db.get(Report, report_id)
    if report is None or not can_view_report(user, report):
        raise HTTPException(404, "Report not found")
    return report_out(db, report, user)


@router.patch("/{report_id}")
def update_report(report_id: int, body: ReportUpdateIn, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    report = db.get(Report, report_id)
    if report is None or (report.reporter_id != user.id and user.role != "admin"):
        raise HTTPException(404, "Report not found")
    if report.status in ("under_investigation", "recovery_pending", "recovered"):
        raise HTTPException(409, "Report cannot be modified while a claim or recovery is active")
    if body.status is not None:
        if body.status == "open" and report.status != "closed" and user.role != "admin":
            raise HTTPException(409, "Only closed reports can be reopened by the reporter")
        if body.status in ("open", "closed"):
            report.status = body.status
    if body.title is not None:
        report.title = body.title.strip()
    if body.description is not None:
        report.description = body.description.strip()
    if body.color is not None:
        report.color = body.color.strip() or None
    if body.brand is not None:
        report.brand = body.brand.strip() or None
    if body.distinctive_marks is not None:
        report.distinctive_marks = body.distinctive_marks.strip() or None
    if body.location_name is not None:
        loc = _location(db, body.location_name.strip(), (body.zone or "").strip())
        report.location_id = loc.id
        report.location_text = body.location_name.strip()
    elif body.zone is not None and report.location_id:
        loc = db.get(Location, report.location_id)
        if loc:
            loc.zone = body.zone.strip()
    if any(v is not None for v in (body.title, body.description, body.color, body.brand, body.distinctive_marks)):
        report.text_embedding_json = None
    persist_item_features(db, report)
    ensure_graph_links(db, report)
    audit(db, user.id, "report.updated", "report", report.id, {"status": report.status})
    db.commit()
    db.refresh(report)
    return report_out(db, report, user)


@router.post("/{report_id}/media", status_code=201)
def add_report_media(
    report_id: int,
    files: list[UploadFile] = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = get_settings()
    report = db.get(Report, report_id)
    if report is None or (report.reporter_id != user.id and user.role != "admin"):
        raise HTTPException(404, "Report not found")
    if report.status in ("under_investigation", "recovery_pending", "recovered"):
        raise HTTPException(409, "Photos are locked while a claim or recovery is active")
    existing = db.scalar(select(func.count(MediaFile.id)).where(MediaFile.report_id == report_id)) or 0
    uploads = [read_upload(f) for f in files if f.filename]
    if not uploads:
        raise HTTPException(400, "No image files provided")
    if existing + len(uploads) > s.max_uploads_per_report:
        raise HTTPException(422, f"At most {s.max_uploads_per_report} photos per report")
    for data, ctype in uploads:
        store_media(db, report.id, data, ctype)
    audit(db, user.id, "media.added", "report", report.id, {"count": len(uploads)})
    db.commit()
    return report_out(db, report, user)


@router.delete("/{report_id}/media/{media_id}")
def delete_report_media(
    report_id: int,
    media_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.get(Report, report_id)
    media = db.get(MediaFile, media_id)
    if report is None or media is None or media.report_id != report.id:
        raise HTTPException(404, "Image not found")
    if report.reporter_id != user.id and user.role != "admin":
        raise HTTPException(404, "Image not found")
    if report.status in ("under_investigation", "recovery_pending", "recovered"):
        raise HTTPException(409, "Photos are locked while a claim or recovery is active")
    delete_media_object(media)
    db.delete(media)
    audit(db, user.id, "media.deleted", "report", report.id, {"media_id": media_id})
    db.commit()
    return {"ok": True}


@router.get("/{report_id}/private-evidence")
def list_private_questions(report_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Finder and admin only. Returns questions, never answers or digests."""
    report = db.get(Report, report_id)
    if report is None or not (is_finder_of(user, report) or user.role == "admin"):
        raise HTTPException(404, "Report not found")
    rows = db.scalars(select(PrivateEvidence).where(PrivateEvidence.report_id == report_id)).all()
    return [{"id": r.id, "question": r.question_text} for r in rows]


@router.post("/{report_id}/private-evidence", status_code=201)
def add_private_question(report_id: int, body: PrivateEvidenceIn, user: User = Depends(get_current_user),
                         db: Session = Depends(get_db)):
    report = db.get(Report, report_id)
    if report is None or not is_finder_of(user, report):
        raise HTTPException(404, "Report not found")
    if report.status not in ("pending_review", "open"):
        raise HTTPException(409, "Verification questions are locked once a claim is under way")
    existing_count = db.scalar(
        select(func.count(PrivateEvidence.id)).where(PrivateEvidence.report_id == report_id)
    ) or 0
    if existing_count >= 5:
        raise HTTPException(422, "At most 5 private verification questions")
    try:
        item = add_private_evidence(db, report.id, body.question, body.answer, get_runtime().secret)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    audit(db, user.id, "private_evidence.added", "report", report.id, {})
    db.commit()
    return {"id": item.id, "question": item.question_text}


@router.delete("/{report_id}/private-evidence/{evidence_id}")
def delete_private_question(report_id: int, evidence_id: int, user: User = Depends(get_current_user),
                            db: Session = Depends(get_db)):
    report = db.get(Report, report_id)
    pe = db.get(PrivateEvidence, evidence_id)
    if report is None or pe is None or pe.report_id != report.id or not (is_finder_of(user, report) or user.role == "admin"):
        raise HTTPException(404, "Verification question not found")
    if report.status not in ("pending_review", "open"):
        raise HTTPException(409, "Verification questions are locked once a claim is under way")
    in_use = db.scalar(select(VerificationCheck.id).where(VerificationCheck.private_evidence_id == pe.id).limit(1))
    if in_use is not None:
        raise HTTPException(409, "This question is referenced by a claim verification record and cannot be deleted")
    db.delete(pe)
    audit(db, user.id, "private_evidence.deleted", "report", report.id, {"evidence_id": evidence_id})
    db.commit()
    return {"ok": True}


@router.post("/{report_id}/matches/run")
def run_report_matches(report_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    limiter.hit(f"match:{user.id}", get_settings().rate_limit_per_minute)
    report = db.get(Report, report_id)
    if report is None or not (is_lost_owner(user, report) or user.role == "admin"):
        raise HTTPException(404, "Report not found")
    if report.report_type != "lost":
        raise HTTPException(422, "Matching runs from lost-item reports")
    if report.status != "open":
        raise HTTPException(409, "Matching is available once staff have approved this report")
    matches = run_matching(db, report, get_runtime(), user.id)
    return {"matches": matches_out(db, matches), "scoring": get_runtime().status["scoring"]["mode"]}


@router.get("/{report_id}/matches")
def list_report_matches(report_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    report = db.get(Report, report_id)
    if report is None or not (is_lost_owner(user, report) or user.role == "admin"):
        raise HTTPException(404, "Report not found")
    rows = db.scalars(select(Match).where(Match.lost_report_id == report_id).order_by(Match.score.desc())).all()
    return matches_out(db, rows)
