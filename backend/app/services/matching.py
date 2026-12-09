from sqlalchemy import delete, select

from agents.description import DescriptionAgent
from agents.supervisor import Supervisor
from intelligence.pipeline import ItemView
from intelligence.text import TextSignature
from intelligence.visual import VisualSignature

from ..models import Event, GraphEdge, ItemFeature, Location, Match, MediaFile, Report
from ..timeutil import utcnow
from .audit import audit, record_traces
from .runtime import Runtime

MAX_RETURNED = 20


def report_text(report: Report) -> str:
    return " ".join(
        filter(
            None,
            [
                report.title,
                report.description,
                report.color,
                report.brand,
                report.distinctive_marks,
                report.category.replace("_", " "),
            ],
        )
    )


def persist_item_features(db, report: Report) -> list[ItemFeature]:
    """Extract structured attributes using DescriptionAgent and store them in item_features."""
    db.execute(delete(ItemFeature).where(ItemFeature.report_id == report.id))
    out = DescriptionAgent().run(report_text(report), is_public=(report.report_type == "found"))
    created: list[ItemFeature] = []
    for f in out.data.get("features", []):
        feat = ItemFeature(
            report_id=report.id,
            key=f["key"][:40],
            value=f["value"][:120],
            is_public=bool(f["is_public"]),
        )
        db.add(feat)
        created.append(feat)
    return created


def ensure_text_signature(db, report: Report, runtime: Runtime) -> TextSignature | None:
    if not runtime.text or not getattr(runtime.text, "is_model", False):
        return None
    if report.text_embedding_json and report.text_embedding_json.get("embedding"):
        return TextSignature.from_dict(report.text_embedding_json)
    sig = runtime.text.encode(report_text(report))
    if sig.embedding:
        report.text_embedding_json = sig.to_dict()
        db.add(report)
    return sig


def item_view(db, report: Report, runtime: Runtime | None = None) -> ItemView:
    media_rows = db.scalars(
        select(MediaFile).where(MediaFile.report_id == report.id).order_by(MediaFile.id)
    ).all()
    visuals = tuple(
        VisualSignature.from_dict(m.signature_json) for m in media_rows if m.signature_json
    )
    loc = db.get(Location, report.location_id) if report.location_id else None
    text_sig = ensure_text_signature(db, report, runtime) if runtime is not None else None
    return ItemView(
        report_id=report.id,
        category=report.category,
        location_id=report.location_id,
        location_zone=loc.zone if loc else None,
        occurred_at=report.occurred_at,
        text=report_text(report),
        visual=visuals[0] if visuals else None,
        visuals=visuals,
        text_sig=text_sig,
    )


def report_meta(db, report: Report) -> dict:
    loc = db.get(Location, report.location_id) if report.location_id else None
    return {
        "location_id": report.location_id,
        "zone": loc.zone if loc else None,
        "occurred_at": report.occurred_at,
    }


def ensure_graph_links(db, report: Report) -> None:
    """Graph model: report -> location ('reported_at') and report -> event ('occurred_on')."""
    if report.location_id:
        exists_loc = db.scalar(
            select(GraphEdge.id).where(
                GraphEdge.src == f"report:{report.id}",
                GraphEdge.dst == f"location:{report.location_id}",
                GraphEdge.relation == "reported_at",
            )
        )
        if exists_loc is None:
            db.add(GraphEdge(src=f"report:{report.id}", dst=f"location:{report.location_id}", relation="reported_at"))
    day = report.occurred_at.date().isoformat()
    event = db.scalars(select(Event).where(Event.location_id == report.location_id, Event.day == day)).first()
    if event is None:
        loc = db.get(Location, report.location_id) if report.location_id else None
        event = Event(
            location_id=report.location_id,
            day=day,
            label=f"{loc.name if loc else report.location_text} on {day}",
        )
        db.add(event)
        db.flush()
    exists_ev = db.scalar(
        select(GraphEdge.id).where(
            GraphEdge.src == f"report:{report.id}",
            GraphEdge.dst == f"event:{event.id}",
            GraphEdge.relation == "occurred_on",
        )
    )
    if exists_ev is None:
        db.add(GraphEdge(src=f"report:{report.id}", dst=f"event:{event.id}", relation="occurred_on"))


def run_matching(db, lost: Report, runtime: Runtime, actor_id: int) -> list[Match]:
    lost_view = item_view(db, lost, runtime)
    candidates = db.scalars(
        select(Report).where(
            Report.report_type == "found",
            Report.status == "open",
            Report.reporter_id != lost.reporter_id,
        )
    ).all()
    if not candidates:
        audit(db, actor_id, "matching.run", "report", lost.id, {"candidates": 0})
        db.commit()
        return []

    edges = [
        {"src": e.src, "dst": e.dst, "relation": e.relation}
        for e in db.scalars(select(GraphEdge)).all()
    ]
    all_reports = {lost.id: lost, **{c.id: c for c in candidates}}
    media_counts = {
        rid: db.scalar(select(MediaFile.id).where(MediaFile.report_id == rid).limit(1)) is not None
        for rid in all_reports
    }
    node_meta = {
        f"report:{rid}": {
            "report_type": r.report_type,
            "category": r.category,
            "has_image": media_counts.get(rid, False),
        }
        for rid, r in all_reports.items()
    }

    cand_inputs = [
        {"found_view": item_view(db, found, runtime), "found_meta": report_meta(db, found)}
        for found in candidates
    ]

    wf = Supervisor().run_matching(
        lost_view=lost_view,
        lost_meta=report_meta(db, lost),
        candidates=cand_inputs,
        edges=edges,
        node_meta=node_meta,
        weights=runtime.weights,
        visual_encoder=runtime.visual,
        text_encoder=runtime.text,
        fusion=runtime.fusion,
        gnn_engine=runtime.gnn,
    )

    results: list[Match] = []
    for item in wf["ranked_results"]:
        found_id = item["found_report_id"]
        res = item["result"]
        match = db.scalar(
            select(Match).where(Match.lost_report_id == lost.id, Match.found_report_id == found_id)
        )
        if match is None:
            match = Match(lost_report_id=lost.id, found_report_id=found_id, created_at=utcnow())
            db.add(match)
        match.score = res.score
        match.components = res.components
        match.explanation = res.explanation
        match.contradictions = res.contradictions
        match.scoring_source = res.scoring_source
        match.visual_source = res.visual_source
        db.flush()

        exists = db.scalar(
            select(GraphEdge.id).where(
                GraphEdge.src == f"report:{lost.id}",
                GraphEdge.dst == f"report:{found_id}",
                GraphEdge.relation == "candidate_for",
            )
        )
        if exists is None:
            db.add(GraphEdge(src=f"report:{lost.id}", dst=f"report:{found_id}", relation="candidate_for"))
        record_traces(db, item["traces"], match_id=match.id)
        results.append(match)

    # Record supervisor & agent-level traces for observability
    non_pair_traces = [t for t in wf["traces"] if t.agent != "matching"]
    record_traces(db, non_pair_traces)

    audit(db, actor_id, "matching.run", "report", lost.id, {"candidates": len(candidates)})
    db.commit()
    results.sort(key=lambda m: m.score, reverse=True)
    return results[:MAX_RETURNED]
