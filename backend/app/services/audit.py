from ..models import AgentEvent, AuditLog, Notification
from ..timeutil import utcnow


def audit(db, actor_id, action: str, entity: str, entity_id, detail: dict | None = None) -> None:
    db.add(AuditLog(actor_id=actor_id, action=action, entity=entity,
                    entity_id=str(entity_id) if entity_id is not None else None,
                    detail=detail or {}, created_at=utcnow()))


def notify(db, user_id: int, message: str, link: str | None = None) -> None:
    db.add(Notification(user_id=user_id, message=message, link=link, is_read=False, created_at=utcnow()))


def record_traces(db, traces, claim_id=None, investigation_id=None, match_id=None) -> None:
    now = utcnow()
    rows = [
        AgentEvent(
            agent=t.agent,
            action=t.action,
            detail=t.detail,
            visibility=t.visibility,
            claim_id=claim_id,
            investigation_id=investigation_id,
            match_id=match_id,
            created_at=now,
        )
        for t in traces
    ]
    if rows:
        db.add_all(rows)
