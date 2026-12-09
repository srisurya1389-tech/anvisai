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


def _active_claims_by_found(db, found_report_ids: list[int]) -> dict[int, Claim]:
    if not found_report_ids:
        return {}
    out: dict[int, Claim] = {}
    for c, fid in db.execute(
        select(Claim, Match.found_report_id)
        .join(Match, Claim.match_id == Match.id)
        .where(Match.found_report_id.in_(found_report_ids), Claim.status != "rejected")
        .order_by(Claim.id.desc())
    ).all():
        out.setdefault(fid, c)
    return out


def reports_out(db, reports: list[Report], viewer: User) -> list[dict]:
    """Batch-serialise reports without N+1 queries."""
    if not reports:
        return []
    rids = [r.id for r in reports]
    loc_ids = list({r.location_id for r in reports if r.location_id})
    locs = {loc.id: loc for loc in db.scalars(select(Location).where(Location.id.in_(loc_ids))).all()} if loc_ids else {}

    media_by_rep: dict[int, list[dict]] = {rid: [] for rid in rids}
    for m in db.scalars(select(MediaFile).where(MediaFile.report_id.in_(rids)).order_by(MediaFile.id)).all():
        media_by_rep[m.report_id].append({
            "id": m.id,
            "url": f"/api/media/{m.id}",
            "content_type": m.content_type,
            "size_bytes": m.size_bytes,
            "storage_backend": m.storage_backend,
        })

    feats_by_rep: dict[int, list[ItemFeature]] = {rid: [] for rid in rids}
    for f in db.scalars(select(ItemFeature).where(ItemFeature.report_id.in_(rids)).order_by(ItemFeature.id)).all():
        feats_by_rep[f.report_id].append(f)

    found_private_ids = [
        r.id for r in reports
        if r.report_type == "found" and (r.reporter_id == viewer.id or viewer.role == "admin")
    ]
    pe_counts: dict[int, int] = {}
    active_claims: dict[int, Claim] = {}
    if found_private_ids:
        for fid, cnt in db.execute(
            select(PrivateEvidence.report_id, func.count(PrivateEvidence.id))
            .where(PrivateEvidence.report_id.in_(found_private_ids))
            .group_by(PrivateEvidence.report_id)
        ).all():
            pe_counts[fid] = int(cnt)
        active_claims = _active_claims_by_found(db, found_private_ids)

    reporters: dict[int, User] = {}
    if viewer.role == "admin":
        rep_ids = list({r.reporter_id for r in reports})
        reporters = {u.id: u for u in db.scalars(select(User).where(User.id.in_(rep_ids))).all()}

    out: list[dict] = []
    for r in reports:
        loc = locs.get(r.location_id) if r.location_id else None
        media = media_by_rep[r.id]
        public_features = [
            {"key": f.key, "value": f.value}
            for f in feats_by_rep[r.id]
            if f.is_public or r.reporter_id == viewer.id or viewer.role == "admin"
        ]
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
            d["private_evidence_count"] = pe_counts.get(r.id, 0)
            active_claim = active_claims.get(r.id)
            d["active_claim_id"] = active_claim.id if active_claim else None
            d["active_claim_status"] = active_claim.status if active_claim else None
        if viewer.role == "admin":
            reporter = reporters.get(r.reporter_id)
            d["reporter_email"] = reporter.email if reporter else ""
            d["reporter_name"] = reporter.full_name if reporter else ""
        out.append(d)
    return out


def report_out(db, r: Report, viewer: User) -> dict:
    return reports_out(db, [r], viewer)[0]


def matches_out(db, matches: list[Match]) -> list[dict]:
    """Batch-serialise candidate matches without N+1 queries."""
    if not matches:
        return []
    found_ids = list({m.found_report_id for m in matches})
    match_ids = [m.id for m in matches]
    founds = {r.id: r for r in db.scalars(select(Report).where(Report.id.in_(found_ids))).all()}
    latest_claims: dict[int, Claim] = {}
    for c in db.scalars(select(Claim).where(Claim.match_id.in_(match_ids)).order_by(Claim.id.desc())).all():
        latest_claims.setdefault(c.match_id, c)
    media_urls: dict[int, list[str]] = {fid: [] for fid in found_ids}
    for mf in db.scalars(select(MediaFile).where(MediaFile.report_id.in_(found_ids)).order_by(MediaFile.id)).all():
        media_urls[mf.report_id].append(f"/api/media/{mf.id}")

    out: list[dict] = []
    for m in matches:
        found = founds[m.found_report_id]
        claim = latest_claims.get(m.id)
        out.append({
            "id": m.id, "score": m.score, "status": m.status, "components": m.components,
            "contradictions": m.contradictions, "explanation": m.explanation,
            "scoring_source": m.scoring_source, "visual_source": m.visual_source,
            "claim_id": claim.id if claim else None, "claim_status": claim.status if claim else None,
            "found_item": {
                "id": found.id, "title": found.title, "description": found.description,
                "category": found.category, "color": found.color or "",
                "brand": found.brand or "", "distinctive_marks": found.distinctive_marks or "",
                "location": found.location_text, "found_at": found.occurred_at.isoformat(),
                "media_urls": media_urls[found.id], "status": found.status,
            },
            "disclaimer": "Similarity is a triage signal only. Ownership is verified by staff, never by a model.",
        })
    return out


def match_out(db, m: Match) -> dict:
    return matches_out(db, [m])[0]


def claims_out(db, claims: list[Claim], viewer: User) -> list[dict]:
    """Batch-serialise claims without N+1 queries."""
    if not claims:
        return []
    cids = [c.id for c in claims]
    mids = list({c.match_id for c in claims})
    matches = {m.id: m for m in db.scalars(select(Match).where(Match.id.in_(mids))).all()}
    fids = list({m.found_report_id for m in matches.values()})
    founds = {r.id: r for r in db.scalars(select(Report).where(Report.id.in_(fids))).all()}
    invs = {
        inv.claim_id: inv
        for inv in db.scalars(select(Investigation).where(Investigation.claim_id.in_(cids))).all()
    }
    inv_ids = [inv.id for inv in invs.values()]
    checks_by_inv: dict[int, list[VerificationCheck]] = {iid: [] for iid in inv_ids}
    if inv_ids:
        for ch in db.scalars(
            select(VerificationCheck)
            .where(VerificationCheck.investigation_id.in_(inv_ids))
            .order_by(VerificationCheck.id)
        ).all():
            checks_by_inv[ch.investigation_id].append(ch)

    issued_claim_ids = set(
        db.scalars(
            select(RecoveryCode.claim_id).where(RecoveryCode.claim_id.in_(cids), RecoveryCode.used_at.is_(None))
        ).all()
    )
    is_admin = viewer.role == "admin"

    out: list[dict] = []
    for c in claims:
        match = matches[c.match_id]
        found = founds[match.found_report_id]
        inv = invs.get(c.id)
        checks = checks_by_inv.get(inv.id, []) if inv else []
        is_claimant = c.claimant_id == viewer.id
        is_finder = found.reporter_id == viewer.id and viewer.role == "finder"
        row = {
            "id": c.id,
            "status": c.status,
            "created_at": c.created_at.isoformat(),
            "item_title": found.title,
            "found_report_id": found.id,
            "match_id": match.id,
            "recovery_code_issued": c.id in issued_claim_ids,
            "prompts": inv.prompts if (inv and (is_claimant or is_admin)) else [],
            "questions": [
                {"check_id": ch.id, "question": ch.question_text, "answered": ch.status == "answered"}
                for ch in checks
            ] if (is_claimant or is_admin) else [],
            "is_finder_view": bool(is_finder and not is_admin and not is_claimant),
        }
        if is_admin:
            row.update({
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
        out.append(row)
    return out


def claim_out(db, c: Claim, viewer: User) -> dict:
    return claims_out(db, [c], viewer)[0]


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
