from sqlalchemy import delete, or_, select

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

    all_reports = {lost.id: lost, **{c.id: c for c in candidates}}
    report_ids = list(all_reports.keys())
    report_keys = [f"report:{rid}" for rid in report_ids]

    # Batch-load MediaFile, Location, and existing Match records to prevent N+1 queries
    media_by_rep: dict[int, list[VisualSignature]] = {rid: [] for rid in report_ids}
    for mf in db.scalars(select(MediaFile).where(MediaFile.report_id.in_(report_ids)).order_by(MediaFile.id)).all():
        if mf.signature_json:
            media_by_rep[mf.report_id].append(VisualSignature.from_dict(mf.signature_json))

    loc_ids = list({r.location_id for r in all_reports.values() if r.location_id})
    locs = {loc.id: loc for loc in db.scalars(select(Location).where(Location.id.in_(loc_ids))).all()} if loc_ids else {}

    def _fast_view(rep: Report) -> ItemView:
        visuals = tuple(media_by_rep.get(rep.id, ()))
        loc = locs.get(rep.location_id) if rep.location_id else None
        text_sig = ensure_text_signature(db, rep, runtime)
        return ItemView(
            report_id=rep.id,
            category=rep.category,
            location_id=rep.location_id,
            location_zone=loc.zone if loc else None,
            occurred_at=rep.occurred_at,
            text=report_text(rep),
            visual=visuals[0] if visuals else None,
            visuals=visuals,
            text_sig=text_sig,
        )

    lost_view = _fast_view(lost)

    # Load 2-hop neighborhood graph around lost + candidates rather than full-table scan
    hop1_rows = db.scalars(
        select(GraphEdge).where(or_(GraphEdge.src.in_(report_keys), GraphEdge.dst.in_(report_keys)))
    ).all()
    anchor_nodes = {e.dst for e in hop1_rows if e.src in report_keys} | {
        e.src for e in hop1_rows if e.dst in report_keys
    }
    if anchor_nodes:
        hop2_rows = db.scalars(
            select(GraphEdge).where(
                or_(GraphEdge.src.in_(list(anchor_nodes)), GraphEdge.dst.in_(list(anchor_nodes)))
            )
        ).all()
    else:
        hop2_rows = []
    seen_edge_ids: set[int] = set()
    edges: list[dict] = []
    for e in (*hop1_rows, *hop2_rows):
        if e.id not in seen_edge_ids:
            seen_edge_ids.add(e.id)
            edges.append({"src": e.src, "dst": e.dst, "relation": e.relation})

    node_meta = {
        f"report:{rid}": {
            "report_type": r.report_type,
            "category": r.category,
            "has_image": bool(media_by_rep.get(rid)),
        }
        for rid, r in all_reports.items()
    }

    cand_inputs = [
        {
            "found_view": _fast_view(found),
            "found_meta": {
                "location_id": found.location_id,
                "zone": locs[found.location_id].zone if found.location_id in locs else None,
                "occurred_at": found.occurred_at,
            },
        }
        for found in candidates
    ]
    lost_meta = {
        "location_id": lost.location_id,
        "zone": locs[lost.location_id].zone if lost.location_id in locs else None,
        "occurred_at": lost.occurred_at,
    }

    wf = Supervisor().run_matching(
        lost_view=lost_view,
        lost_meta=lost_meta,
        candidates=cand_inputs,
        edges=edges,
        node_meta=node_meta,
        weights=runtime.weights,
        visual_encoder=runtime.visual,
        text_encoder=runtime.text,
        fusion=runtime.fusion,
        gnn_engine=runtime.gnn,
    )

    existing_matches = {
        m.found_report_id: m
        for m in db.scalars(select(Match).where(Match.lost_report_id == lost.id)).all()
    }
    existing_cand_edges = {
        e.dst
        for e in db.scalars(
            select(GraphEdge).where(
                GraphEdge.src == f"report:{lost.id}",
                GraphEdge.relation == "candidate_for",
            )
        ).all()
    }

    results: list[Match] = []
    match_traces: list[tuple[Match, list]] = []
    for item in wf["ranked_results"]:
        found_id = item["found_report_id"]
        res = item["result"]
        match = existing_matches.get(found_id)
        if match is None:
            match = Match(lost_report_id=lost.id, found_report_id=found_id, created_at=utcnow())
            db.add(match)
        match.score = res.score
        match.components = res.components
        match.explanation = res.explanation
        match.contradictions = res.contradictions
        match.scoring_source = res.scoring_source
        match.visual_source = res.visual_source

        dst_key = f"report:{found_id}"
        if dst_key not in existing_cand_edges:
            db.add(GraphEdge(src=f"report:{lost.id}", dst=dst_key, relation="candidate_for"))
            existing_cand_edges.add(dst_key)
        match_traces.append((match, item["traces"]))
        results.append(match)

    db.flush()
    for match, traces in match_traces:
        record_traces(db, traces, match_id=match.id)

    # Record supervisor & agent-level traces for observability
    non_pair_traces = [t for t in wf["traces"] if t.agent != "matching"]
    record_traces(db, non_pair_traces)

    audit(db, actor_id, "matching.run", "report", lost.id, {"candidates": len(candidates)})
    db.commit()
    results.sort(key=lambda m: m.score, reverse=True)
    return results[:MAX_RETURNED]
