"""Comprehensive scenario, security, Active Evidence Discovery, and fallback resilience tests."""
from __future__ import annotations

import io
from datetime import datetime

import jwt
import pytest
from PIL import Image
from starlette.requests import Request

from agents.investigation import InvestigationAgent
from backend.app.config import _normalise_db_url, get_settings
from backend.app.ratelimit import client_ip
from backend.app.security import JWT_ALGORITHM
from backend.app.services.storage import LocalStorageBackend
from intelligence.discovery import discover_evidence
from intelligence.gnn import load_gnn_engine
from intelligence.pipeline import ItemView, evaluate_pair
from intelligence.scoring import load_fusion_model, load_weights
from intelligence.text import build_text_encoder
from intelligence.visual import FallbackVisualEncoder, build_visual_encoder

from .conftest import PASSWORD, login_admin, png_bytes, register
from .test_api import FOUND_FORM, LOST_FORM, post_report


def test_similar_looking_but_different_objects_are_separated():
    """Scenario 2: Two dark wallets where wrong brand & serial digits reduce score below exact match."""
    enc = FallbackVisualEncoder()
    weights = load_weights(None)
    dark_img = enc.signature(png_bytes((22, 22, 24)))
    lost = ItemView(
        report_id=1,
        category="wallets_cards",
        location_id=10,
        location_zone="north",
        occurred_at=datetime(2026, 1, 10, 9, 0),
        text="black leather wallet Fossil scratch corner serial 998123",
        visual=dark_img,
    )
    true_match = ItemView(
        report_id=2,
        category="wallets_cards",
        location_id=10,
        location_zone="north",
        occurred_at=datetime(2026, 1, 10, 12, 0),
        text="black leather wallet Fossil scratch corner serial 998123",
        visual=dark_img,
    )
    distractor = ItemView(
        report_id=3,
        category="wallets_cards",
        location_id=10,
        location_zone="north",
        occurred_at=datetime(2026, 1, 10, 12, 0),
        text="black leather wallet Titan scratch corner serial 441200",
        visual=dark_img,
    )
    r_true = evaluate_pair(lost, true_match, weights, enc)
    r_dist = evaluate_pair(lost, distractor, weights, enc)
    assert r_true.score > r_dist.score
    assert any("brand differs" in c or "digits differ" in c for c in r_dist.contradictions)


def test_multiple_and_competing_ownership_claims(client):
    """Scenario 3: Concurrent double-claim blocked; sequential competing claim flagged by CriticAgent."""
    finder = register(client, "comp-finder@example.com", "finder")
    owner1 = register(client, "comp-o1@example.com", "owner")
    owner2 = register(client, "comp-o2@example.com", "owner")
    admin = login_admin(client)

    evidence = '[{"question": "What is printed inside the coin pocket?", "answer": "blue fox sticker"}]'
    found_res = post_report(client, finder, FOUND_FORM, evidence=evidence)
    assert found_res.status_code == 201, found_res.text
    found_id = found_res.json()["id"]
    lost1_id = post_report(client, owner1, LOST_FORM).json()["id"]
    lost2_id = post_report(client, owner2, LOST_FORM).json()["id"]
    for rid in (found_id, lost1_id, lost2_id):
        assert client.post(
            f"/api/admin/reports/{rid}/review", json={"decision": "approve", "note": ""}, headers=admin
        ).status_code == 200

    m1 = client.post(f"/api/reports/{lost1_id}/matches/run", headers=owner1).json()["matches"][0]["id"]
    m2 = client.post(f"/api/reports/{lost2_id}/matches/run", headers=owner2).json()["matches"][0]["id"]

    # Owner 1 opens a claim -> found item locks into under_investigation
    c1 = client.post(
        f"/api/matches/{m1}/claims",
        headers=owner1,
        json={"statement": "It is my black Fossil leather wallet with a corner scratch."},
    )
    assert c1.status_code == 201
    c1_id = c1.json()["id"]

    # Owner 2 cannot claim while Owner 1's claim is active (409)
    c2_blocked = client.post(
        f"/api/matches/{m2}/claims",
        headers=owner2,
        json={"statement": "Actually this black Fossil wallet belongs to me."},
    )
    assert c2_blocked.status_code == 409

    # Reject Owner 1's claim -> item returns to open, then Owner 2 claims and CriticAgent flags competition
    assert client.post(
        f"/api/admin/claims/{c1_id}/decision",
        headers=admin,
        json={"decision": "reject", "note": "Insufficient ownership proof"},
    ).status_code == 200

    c2 = client.post(
        f"/api/matches/{m2}/claims",
        headers=owner2,
        json={"statement": "Black Fossil wallet with blue fox sticker inside pocket."},
    )
    assert c2.status_code == 201
    c2_id = c2.json()["id"]
    q_id = c2.json()["questions"][0]["check_id"]
    assert client.post(
        f"/api/claims/{c2_id}/answers", headers=owner2, json={"answers": {str(q_id): "blue fox sticker"}}
    ).status_code == 200

    adm_detail = client.get(f"/api/admin/claims/{c2_id}", headers=admin).json()
    assert "competing_claims_on_item" in adm_detail["critic_flags"]


def test_active_evidence_discovery_gaps_and_question_ranking():
    """Scenario 5 & Problem Alignment: Active Evidence Discovery finds gaps & ranks diagnostic questions."""
    discovery = discover_evidence(
        item_text="black Fossil leather wallet with corner scratch serial 884421",
        claimant_statement="It is a black Fossil wallet",  # omits marks, serial digits, and wallet contents
        category="wallets_cards",
        match_components={"visual": 0.0, "text": 0.6, "location": 0.2, "time": 0.3, "attributes": 0.7, "graph": 0.0},
        match_contradictions=["brand differs"],
        private_checks=[
            {"private_evidence_id": 1, "question": "What colour and brand is this wallet?"},  # already volunteered!
            {"private_evidence_id": 2, "question": "What cards or photo are inside the hidden coin slot?"},
        ],
    )
    assert discovery["questions"][0]["private_evidence_id"] == 2  # higher novelty / addresses gap!
    assert discovery["questions"][0]["diagnostic_score"] > discovery["questions"][1]["diagnostic_score"]
    assert any("serial" in m or "digits" in m for m in discovery["missing_evidence"])
    assert any("wallet contents" in m for m in discovery["missing_evidence"])
    assert any("visual photo comparison unavailable" in m for m in discovery["missing_evidence"])
    assert 0.0 <= discovery["evidence_completeness"] < 1.0

    # InvestigationAgent exposes the same structured discovery cleanly without leaking private answers
    out = InvestigationAgent().run(
        item_text="black Fossil wallet",
        claimant_statement="I lost my wallet",
        private_checks=[{"private_evidence_id": 2, "question": "What sticker is inside?"}],
        category="wallets_cards",
    )
    assert out.data["questions"][0]["private_evidence_id"] == 2
    assert any(t.visibility == "admin" and "evidence_completeness" in t.detail for t in out.traces)


def test_failed_ai_services_degrade_to_honest_fallbacks(tmp_path):
    """Scenario 9: Unavailable encoders or corrupt checkpoints fall back cleanly without 500s."""
    vis, v_stat = build_visual_encoder(True, "nonexistent-clip-model-xyz", "invalid-weights")
    assert v_stat["mode"] == "fallback" and vis.is_model is False

    txt, t_stat = build_text_encoder(True, "C:/nonexistent-st-model-path-xyz")
    assert t_stat["mode"] == "fallback" and txt.is_model is False

    bad_ckpt = tmp_path / "corrupt.pt"
    bad_ckpt.write_bytes(b"not a valid pytorch file")
    assert load_fusion_model(str(bad_ckpt)) is None
    gnn, g_stat = load_gnn_engine(str(bad_ckpt))
    assert gnn.is_model is False and g_stat["mode"] == "fallback"


def test_security_hardening_uploads_traversal_jwt_and_search_escaping(client, tmp_path):
    """Scenarios 6, 7, 8 & 10: Security hardening across uploads, storage, JWT, search, recovery lockout."""
    # Path traversal containment in LocalStorageBackend
    storage = LocalStorageBackend(tmp_path)
    with pytest.raises(ValueError):
        storage.save("../../etc/passwd", b"x", "text/plain")

    # Tiny (<8px) and whitespace inputs rejected
    finder = register(client, "sec-f@example.com", "finder")
    tiny = io.BytesIO()
    Image.new("RGB", (4, 4), (10, 10, 10)).save(tiny, format="PNG")
    r_tiny = client.post(
        "/api/reports",
        data=dict(FOUND_FORM, private_evidence="[]"),
        files=[("files", ("tiny.png", tiny.getvalue(), "image/png"))],
        headers=finder,
    )
    assert r_tiny.status_code == 422

    # Whitespace-only password / title rejected
    r_ws = client.post(
        "/api/auth/register",
        json={"email": "ws@example.com", "full_name": "     ", "password": "          ", "role": "owner"},
    )
    assert r_ws.status_code == 422

    # Weak/wrong-type JWT token rejected
    bad_tok = jwt.encode(
        {"sub": "1", "role": "admin", "type": "refresh", "iat": 1700000000, "exp": 9999999999},
        get_settings().secret_key,
        algorithm=JWT_ALGORITHM,
    )
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {bad_tok}"}).status_code == 401

    # Postgres URL normalization helper
    assert _normalise_db_url("postgres://u:p@h:5432/d") == "postgresql+psycopg://u:p@h:5432/d"
    assert _normalise_db_url("postgresql://u:p@h:5432/d") == "postgresql+psycopg://u:p@h:5432/d"

    # LIKE wildcard escaping on Browse: '%' must not match arbitrary reports
    admin = login_admin(client)
    rid = post_report(client, finder, FOUND_FORM).json()["id"]
    assert client.post(
        f"/api/admin/reports/{rid}/review", json={"decision": "approve", "note": ""}, headers=admin
    ).status_code == 200
    owner = register(client, "sec-o@example.com", "owner")
    assert client.get("/api/reports", params={"q": "%"}, headers=owner).json() == []

    # Spoofed X-Forwarded-For uses rightmost proxy hop for non-localhost peers
    scope = {
        "type": "http",
        "headers": [(b"x-forwarded-for", b"1.2.3.4, 203.0.113.9")],
        "client": ("10.0.0.1", 12345),
    }
    assert client_ip(Request(scope)) == "203.0.113.9"


def test_recovery_code_locks_after_max_attempts_and_refuses_owner(client):
    """Scenario 10: Recovery code locks after 5 wrong guesses and claimants get 403."""
    finder = register(client, "rec-f@example.com", "finder")
    owner = register(client, "rec-o@example.com", "owner")
    admin = login_admin(client)

    found_id = post_report(client, finder, FOUND_FORM).json()["id"]
    lost_id = post_report(client, owner, LOST_FORM).json()["id"]
    for rid in (found_id, lost_id):
        client.post(f"/api/admin/reports/{rid}/review", json={"decision": "approve", "note": ""}, headers=admin)
    mid = client.post(f"/api/reports/{lost_id}/matches/run", headers=owner).json()["matches"][0]["id"]
    cid = client.post(
        f"/api/matches/{mid}/claims",
        headers=owner,
        json={"statement": "Black Fossil leather wallet with corner scratch."},
    ).json()["id"]
    client.post(f"/api/claims/{cid}/answers", headers=owner, json={"answers": {}})
    code = client.post(
        f"/api/admin/claims/{cid}/decision", headers=admin, json={"decision": "approve", "note": "ID checked"}
    ).json()["recovery_code"]

    # Claimant (owner) cannot self-confirm recovery
    assert client.post("/api/recoveries/confirm", headers=owner, json={"claim_id": cid, "code": code}).status_code == 403

    # 5 wrong attempts exhaust limit, 6th refuses even the valid code!
    for _ in range(5):
        assert client.post(
            "/api/recoveries/confirm", headers=finder, json={"claim_id": cid, "code": "000000-000000"}
        ).status_code == 400
    locked = client.post("/api/recoveries/confirm", headers=finder, json={"claim_id": cid, "code": code})
    assert locked.status_code == 400 and "too many" in locked.text


def test_exif_gps_metadata_stripped_on_upload(client):
    """Privacy & Security: EXIF/GPS metadata in uploaded JPEGs is stripped before storage."""
    finder = register(client, "exif-f@example.com", "finder")
    admin = login_admin(client)
    exif = Image.Exif()
    exif[0x010F] = "TestPhone"
    exif[0x0110] = "ModelX"
    exif[0x8825] = {1: "N", 2: (17.0, 25.0, 0.0)}  # GPSInfo IFD
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (40, 80, 120)).save(buf, format="JPEG", exif=exif)

    res = client.post(
        "/api/reports",
        data=dict(FOUND_FORM, private_evidence="[]"),
        files=[("files", ("photo.jpg", buf.getvalue(), "image/jpeg"))],
        headers=finder,
    )
    assert res.status_code == 201, res.text
    media_url = res.json()["media"][0]["url"]

    fetched = client.get(media_url, headers=admin)
    assert fetched.status_code == 200
    with Image.open(io.BytesIO(fetched.content)) as saved_img:
        assert len(saved_img.getexif()) == 0


def test_batch_claim_match_serializers_and_evaluation_e2e(client, db):
    """Batch claim/match serializers and end-to-end evaluation metrics remain consistent."""
    from backend.app.models import Claim, Match, User
    from backend.app.serializers import claim_out, claims_out, match_out, matches_out
    from sqlalchemy import select

    finder = register(client, "batch-f@example.com", "finder")
    owner = register(client, "batch-o@example.com", "owner")
    admin = login_admin(client)

    fid = post_report(client, finder, FOUND_FORM).json()["id"]
    lid = post_report(client, owner, LOST_FORM).json()["id"]
    for rid in (fid, lid):
        client.post(f"/api/admin/reports/{rid}/review", json={"decision": "approve", "note": ""}, headers=admin)
    client.post(f"/api/reports/{lid}/matches/run", headers=owner)
    m_list = client.get(f"/api/reports/{lid}/matches", headers=owner).json()
    assert len(m_list) == 1
    cid = client.post(
        f"/api/matches/{m_list[0]['id']}/claims",
        headers=owner,
        json={"statement": "Black Fossil wallet lost near Central Library."},
    ).json()["id"]

    viewer = db.scalar(select(User).where(User.email == "batch-o@example.com"))
    m_rows = db.scalars(select(Match)).all()
    c_rows = db.scalars(select(Claim)).all()
    assert matches_out(db, m_rows) == [match_out(db, m) for m in m_rows]
    assert claims_out(db, c_rows, viewer) == [claim_out(db, c, viewer) for c in c_rows]

    ev = client.get("/api/admin/evaluation", headers=admin)
    assert ev.status_code == 200 and ev.json()["claims_by_status"]["investigating"] >= 1
    assert cid > 0


def test_production_startup_validation_rejects_unsafe_config(monkeypatch):
    """Section 3: Production startup validation rejects weak secrets, wildcard CORS, and missing GCS_BUCKET."""
    from backend.app.config import Settings, validate_startup_config
    from backend.app.services.storage import get_storage_backend

    monkeypatch.delenv("VERCEL", raising=False)
    monkeypatch.setattr("backend.app.config._ON_VERCEL", False)

    strong = "x" * 40
    # 1. Weak or placeholder SECRET_KEY rejected in production
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        validate_startup_config(Settings(app_env="production", secret_key="replace-with-a-long-random-value-of-at-least-32-characters"))

    # 2. Wildcard CORS rejected in production
    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        validate_startup_config(Settings(app_env="production", secret_key=strong, cors_origins="*"))

    # 3. Missing GCS_BUCKET rejected when STORAGE_BACKEND=gcs
    with pytest.raises(RuntimeError, match="GCS_BUCKET"):
        validate_startup_config(Settings(app_env="production", secret_key=strong, storage_backend="gcs", gcs_bucket=""))

    # 4. Placeholder ADMIN_PASSWORD rejected in production
    with pytest.raises(RuntimeError, match="ADMIN_PASSWORD"):
        validate_startup_config(
            Settings(
                app_env="production",
                secret_key=strong,
                admin_email="admin@example.edu",
                admin_password="replace-with-a-strong-password",
            )
        )

    # 5. Valid production config passes with zero warnings
    warnings = validate_startup_config(
        Settings(
            app_env="production",
            secret_key=strong,
            cors_origins="https://anvis.example.com",
            storage_backend="gcs",
            gcs_bucket="anvis-media-prod",
            demo_mode=False,
        )
    )
    assert warnings == []

    # 6. Production GCS failure raises instead of silently writing to ephemeral local disk
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", strong)
    monkeypatch.setenv("STORAGE_BACKEND", "gcs")
    monkeypatch.setenv("GCS_BUCKET", "anvis-media-prod")
    get_settings.cache_clear()
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("backend.app.services.storage.GCSStorageBackend", lambda *a, **k: (_ for _ in ()).throw(OSError("no creds")))
        with pytest.raises(RuntimeError, match="GCS storage init failed"):
            get_storage_backend()
    get_settings.cache_clear()


def test_ai_audit_trail_and_e2e_evidence_integrity(client):
    """Section 5 & 6: Complete E2E workflow + audit logs + agent traces + non-approval invariant."""
    # Register & Login cleanly (not relying on register token)
    reg_o = client.post(
        "/api/auth/register",
        json={"email": "e2e-owner@example.com", "full_name": "E2E Owner", "password": PASSWORD, "role": "owner"},
    )
    reg_f = client.post(
        "/api/auth/register",
        json={"email": "e2e-finder@example.com", "full_name": "E2E Finder", "password": PASSWORD, "role": "finder"},
    )
    assert reg_o.status_code == 201 and reg_f.status_code == 201
    o_tok = client.post("/api/auth/login", json={"email": "e2e-owner@example.com", "password": PASSWORD}).json()["access_token"]
    f_tok = client.post("/api/auth/login", json={"email": "e2e-finder@example.com", "password": PASSWORD}).json()["access_token"]
    owner = {"Authorization": f"Bearer {o_tok}"}
    finder = {"Authorization": f"Bearer {f_tok}"}
    admin = login_admin(client)

    evidence = '[{"question": "What card is tucked inside the rear pocket?", "answer": "library silver pass"}]'
    fid = post_report(client, finder, FOUND_FORM, evidence=evidence).json()["id"]
    lid = post_report(client, owner, LOST_FORM).json()["id"]
    for rid in (fid, lid):
        assert client.post(f"/api/admin/reports/{rid}/review", json={"decision": "approve", "note": ""}, headers=admin).status_code == 200

    run_res = client.post(f"/api/reports/{lid}/matches/run", headers=owner)
    assert run_res.status_code == 200
    matches = run_res.json()["matches"]
    assert matches and matches[0]["found_item"]["id"] == fid

    claim = client.post(
        f"/api/matches/{matches[0]['id']}/claims",
        headers=owner,
        json={"statement": "Lost my black Fossil wallet near the library."},
    ).json()
    cid = claim["id"]
    qid = claim["questions"][0]["check_id"]
    assert claim["prompts"]  # Active Evidence Discovery prompts populated

    # Answer verification & confirm AI leaves final decision strictly to human admin
    ans = client.post(f"/api/claims/{cid}/answers", headers=owner, json={"answers": {str(qid): "library silver pass"}})
    assert ans.status_code == 200
    assert ans.json()["status"] in ("awaiting_admin_review", "escalated")

    decision = client.post(
        f"/api/admin/claims/{cid}/decision", headers=admin, json={"decision": "approve", "note": "Human staff verified"}
    )
    assert decision.status_code == 200
    code = decision.json()["recovery_code"]

    rec = client.post("/api/recoveries/confirm", headers=finder, json={"claim_id": cid, "code": code})
    assert rec.status_code == 200 and rec.json()["status"] == "recovered"

    # Verify structured audit log + LangGraph/agent traces recorded for this E2E lifecycle
    audits = client.get("/api/admin/audit", headers=admin).json()
    actions = {a["action"] for a in audits}
    assert {"auth.register", "auth.login", "report.created", "matching.run", "claim.opened", "claim.answers_submitted", "claim.approved", "recovery.confirmed"}.issubset(actions)

    events = client.get("/api/admin/agent-events", headers=admin).json()
    agents_logged = {e["agent"] for e in events}
    assert {"vision", "description", "location_time", "graph", "matching", "investigation", "verification", "critic", "supervisor"}.issubset(agents_logged)


def test_session_refresh_case_insensitive_location_and_postgres_url(client, db):
    """College deployment: token refresh, case-insensitive locations, clock-skew tolerance, and Postgres URLs."""
    from datetime import timedelta
    from backend.app.models import Report
    from backend.app.timeutil import utcnow
    from sqlalchemy import select

    assert _normalise_db_url("postgres://u:p@host:6543/db?pgbouncer=true&sslmode=require") == "postgresql+psycopg://u:p@host:6543/db?sslmode=require"

    owner = register(client, "college-o@example.edu", "owner")
    finder = register(client, "college-f@example.edu", "finder")

    # Token refresh returns valid new JWT for active session
    ref = client.post("/api/auth/refresh", headers=owner)
    assert ref.status_code == 200
    refreshed = {"Authorization": f"Bearer {ref.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=refreshed).status_code == 200

    # Slight client clock skew (+90s) and different location casing unify onto same Location ID
    now_plus_90s = (utcnow() + timedelta(seconds=90)).isoformat()
    f_form = dict(FOUND_FORM, location_name="Main Library", occurred_at=now_plus_90s)
    l_form = dict(LOST_FORM, location_name="main library", occurred_at=now_plus_90s)
    fid = post_report(client, finder, f_form).json()["id"]
    lid = post_report(client, refreshed, l_form).json()["id"]
    r_found = db.get(Report, fid)
    r_lost = db.get(Report, lid)
    assert r_found.location_id is not None and r_found.location_id == r_lost.location_id

    # Re-login with same password & mixed-case/whitespace email succeeds consistently
    relogin = client.post(
        "/api/auth/login",
        json={"email": "  College-O@Example.EDU ", "password": PASSWORD},
    )
    assert relogin.status_code == 200
    hdr2 = {"Authorization": f"Bearer {relogin.json()['access_token']}"}
    assert client.get("/api/reports/mine", headers=hdr2).status_code == 200




