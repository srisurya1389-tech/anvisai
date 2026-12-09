from datetime import timedelta

from sqlalchemy import func, select, update

from agents.base import Trace
from agents.recovery import RecoveryAgent
from agents.supervisor import Supervisor

from ..config import get_settings
from ..models import Claim, Investigation, Match, PrivateEvidence, Report, VerificationCheck
from ..timeutil import utcnow
from .audit import audit, notify, record_traces
from .matching import item_view
from .recovery import issue_recovery_code
from .runtime import Runtime

OPEN_CLAIM_STATES = ("investigating", "escalated", "awaiting_admin_review")


class ClaimStateError(ValueError):
    pass


def open_claim(db, match: Match, claimant_id: int, statement: str, runtime: Runtime) -> Claim:
    if match.status == "claimed":
        raise ClaimStateError("this match has already been recovered")
    locked = db.execute(
        update(Report)
        .where(Report.id == match.found_report_id, Report.status == "open")
        .values(status="under_investigation")
    )
    if locked.rowcount == 0:
        raise ClaimStateError("this found item already has an active claim")
    found = db.get(Report, match.found_report_id)
    lost = db.get(Report, match.lost_report_id)

    claim = Claim(match_id=match.id, claimant_id=claimant_id, statement=statement,
                  status="investigating", created_at=utcnow())
    db.add(claim)
    db.flush()

    privates = db.scalars(select(PrivateEvidence).where(PrivateEvidence.report_id == found.id)).all()
    out = Supervisor().open_investigation(
        item_text=item_view(db, found).text,
        claimant_statement=statement,
        private_checks=[{"private_evidence_id": p.id, "question": p.question_text} for p in privates],
        category=found.category,
        lost_text=item_view(db, lost).text if lost else None,
        match_components=match.components,
        match_contradictions=match.contradictions,
    )
    d = out.data
    inv = Investigation(claim_id=claim.id,
                        triage_confidence=round(0.5 * match.score, 4),
                        matching_attributes=d["matching_attributes"],
                        missing_evidence=d["missing_evidence"],
                        contradictions=d["contradictions"],
                        critic_flags=[], prompts=d["prompts"], updated_at=utcnow())
    db.add(inv)
    db.flush()
    for q in d["questions"]:
        db.add(VerificationCheck(investigation_id=inv.id, private_evidence_id=q["private_evidence_id"],
                                 question_text=q["question"], status="pending"))
    match.status = "candidate"
    db.flush()
    record_traces(db, out.traces, claim_id=claim.id, investigation_id=inv.id)
    if privates:
        notify(db, claimant_id, "Your claim is open. Answer the ownership verification questions to continue.",
               f"/app/claims/{claim.id}")
    else:
        notify(db, claimant_id, "Your claim is open. Confirm your statement to submit for staff review.",
               f"/app/claims/{claim.id}/verify")
    notify(db, found.reporter_id, "A claim was submitted for an item you found. Staff will review it.",
           f"/app/reports/{found.id}")
    audit(db, claimant_id, "claim.opened", "claim", claim.id, {"match_id": match.id})
    db.commit()
    return claim


def submit_answers(db, claim: Claim, answers: dict[int, str], runtime: Runtime) -> None:
    if claim.status != "investigating":
        raise ClaimStateError("answers have already been submitted for this claim")
    inv = db.scalar(select(Investigation).where(Investigation.claim_id == claim.id))
    checks = db.scalars(select(VerificationCheck).where(VerificationCheck.investigation_id == inv.id)).all()
    if any(c.id not in answers for c in checks):
        raise ClaimStateError("please answer every verification question")
    inputs = []
    for c in checks:
        pe = db.get(PrivateEvidence, c.private_evidence_id)
        inputs.append({"check_id": c.id, "salt": pe.salt, "token_hashes": pe.token_hashes})
    match = db.get(Match, claim.match_id)
    found = db.get(Report, match.found_report_id)
    since = utcnow() - timedelta(hours=24)
    prior = db.scalar(select(func.count(Claim.id)).join(Match, Claim.match_id == Match.id)
                      .where(Claim.claimant_id == claim.claimant_id, Match.found_report_id == found.id)) or 0
    competing = db.scalar(
        select(func.count(Claim.id))
        .join(Match, Claim.match_id == Match.id)
        .where(Match.found_report_id == found.id, Claim.claimant_id != claim.claimant_id)
    ) or 0
    recent = db.scalar(select(func.count(Claim.id))
                       .where(Claim.claimant_id == claim.claimant_id, Claim.created_at >= since)) or 0

    result = Supervisor().evaluate(
        checks=inputs, answers=answers, secret=runtime.secret, contradictions=inv.contradictions,
        match_score=match.score, claimant_id=claim.claimant_id, finder_id=found.reporter_id,
        prior_claims_same_item=prior - 1, competing_claims_same_item=competing, claims_last_24h=recent,
    )
    graded = {r["check_id"]: r for r in result["verification"]["results"]}
    for c in checks:
        r = graded.get(c.id)
        if r and r["result"] is not None:
            c.status, c.result, c.score, c.answered_at = "answered", r["result"], r["score"], utcnow()
    inv.critic_flags = result["critic"]["flags"]
    inv.triage_confidence = result["triage_confidence"]
    inv.updated_at = utcnow()
    claim.status = result["next_status"]
    db.flush()
    record_traces(db, result["traces"], claim_id=claim.id, investigation_id=inv.id)
    record_traces(db, [Trace("claims", "answers received",
                             {"message": "Your answers were received and are under review by staff."},
                             "claimant")], claim_id=claim.id)
    notify(db, claim.claimant_id, "Your answers were received. Staff will review your claim.", f"/app/claims/{claim.id}")
    audit(db, claim.claimant_id, "claim.answers_submitted", "claim", claim.id, {"next_status": claim.status})
    db.commit()


def decide_claim(db, claim: Claim, admin_id: int, decision: str, note: str):
    """Admin-only path. On approval returns (plaintext recovery code shown once, pickup guidance)."""
    match = db.get(Match, claim.match_id)
    found = db.get(Report, match.found_report_id)
    lost = db.get(Report, match.lost_report_id)
    claim.reviewer_id, claim.reviewer_note, claim.decided_at = admin_id, note, utcnow()
    if decision == "approve":
        if claim.status not in ("awaiting_admin_review", "escalated"):
            raise ClaimStateError("the claim must have submitted answers before it can be approved")
        if claim.status == "escalated" and len(note.strip()) < 5:
            raise ClaimStateError("a reviewer note is required to approve an escalated claim")
        claim.status = "approved"
        match.status = "claimed"
        found.status = "recovery_pending"
        lost.status = "recovery_pending"
        code = issue_recovery_code(db, claim, admin_id)
        pickup = RecoveryAgent().run(claim_status="approved", item_title=found.title,
                                     code_ttl_hours=get_settings().recovery_code_ttl_hours)
        notify(db, claim.claimant_id,
               "Your claim was approved. Collect your item at the lost & found desk with the recovery code from staff.",
               f"/app/claims/{claim.id}/recovery")
        notify(db, found.reporter_id,
               f"A claim for '{found.title}' was approved. Use the recovery confirmation page when handing over the item.",
               f"/app/claims/{claim.id}/recovery")
        audit(db, admin_id, "claim.approved", "claim", claim.id, {"note": note})
        db.commit()
        return code, pickup.data
    if claim.status in ("approved", "recovered", "rejected"):
        raise ClaimStateError("this claim has already been decided")
    claim.status = "rejected"
    found.status = "open"
    lost.status = "open"
    notify(db, claim.claimant_id, "Your claim was not approved. You can contact staff for more information.",
           f"/app/claims/{claim.id}")
    audit(db, admin_id, "claim.rejected", "claim", claim.id, {"note": note})
    db.commit()
    return None, None
