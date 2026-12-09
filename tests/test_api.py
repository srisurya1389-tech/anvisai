from sqlalchemy import select

from backend.app.models import PrivateEvidence, RecoveryCode

from .conftest import PASSWORD, login_admin, png_bytes, register

FOUND_FORM = {
    "report_type": "found", "title": "Black leather wallet", "description": "Black leather wallet, Fossil brand, found on a bench",
    "category": "wallets_cards", "color": "black", "brand": "Fossil", "distinctive_marks": "small scratch on corner",
    "location_name": "Central Library", "zone": "north", "occurred_at": "2025-01-11T10:00:00",
}
LOST_FORM = {
    "report_type": "lost", "title": "Lost black wallet", "description": "My black leather wallet by Fossil went missing",
    "category": "wallets_cards", "color": "black", "brand": "Fossil", "location_name": "Central Library",
    "zone": "north", "occurred_at": "2025-01-10T09:00:00",
}


def post_report(client, headers, form, evidence="[]", files=True):
    data = dict(form, private_evidence=evidence)
    fl = [("files", ("item.png", png_bytes((15, 15, 15)), "image/png"))] if files else None
    return client.post("/api/reports", data=data, files=fl, headers=headers)


def test_register_login_me_and_duplicate(client):
    h = register(client, "owner1@example.com", "owner")
    assert client.get("/api/auth/me", headers=h).json()["role"] == "owner"
    dup = client.post("/api/auth/register", json={"email": "owner1@example.com", "full_name": "X Y",
                                                  "password": PASSWORD, "role": "owner"})
    assert dup.status_code == 409
    bad = client.post("/api/auth/login", json={"email": "owner1@example.com", "password": "wrong-password"})
    assert bad.status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer nonsense"}).status_code == 401
    assert client.get("/api/auth/me").status_code == 401


def test_register_cannot_choose_admin(client):
    r = client.post("/api/auth/register", json={"email": "sneaky@example.com", "full_name": "Sneaky User",
                                                "password": PASSWORD, "role": "admin"})
    assert r.status_code == 422


def test_role_enforcement_on_reporting(client):
    owner = register(client, "owner@example.com", "owner")
    finder = register(client, "finder@example.com", "finder")
    assert post_report(client, finder, LOST_FORM).status_code == 403
    assert post_report(client, owner, FOUND_FORM).status_code == 403
    admin = login_admin(client)
    assert post_report(client, admin, LOST_FORM).status_code == 403


def test_upload_validation(client):
    finder = register(client, "f2@example.com", "finder")
    r = client.post("/api/reports", data=dict(FOUND_FORM, private_evidence="[]"),
                    files=[("files", ("x.txt", b"hello world", "text/plain"))], headers=finder)
    assert r.status_code == 415
    r = client.post("/api/reports", data=dict(FOUND_FORM, private_evidence="[]"),
                    files=[("files", ("x.png", b"\x89PNG\r\n\x1a\n" + b"garbage", "image/png"))], headers=finder)
    assert r.status_code == 400


def test_new_reports_need_admin_approval_before_visibility(client):
    finder = register(client, "f3@example.com", "finder")
    owner = register(client, "o3@example.com", "owner")
    created = post_report(client, finder, FOUND_FORM)
    assert created.status_code == 201, created.text
    rid = created.json()["id"]
    assert created.json()["status"] == "pending_review"
    assert client.get("/api/reports", headers=owner).json() == []
    admin = login_admin(client)
    r = client.post(f"/api/admin/reports/{rid}/review", json={"decision": "approve", "note": ""}, headers=admin)
    assert r.status_code == 200
    assert [x["id"] for x in client.get("/api/reports", headers=owner).json()] == [rid]


def test_lost_reports_are_private_to_owner_and_admin(client):
    owner = register(client, "o4@example.com", "owner")
    other = register(client, "o5@example.com", "owner")
    rid = post_report(client, owner, LOST_FORM).json()["id"]
    assert client.get(f"/api/reports/{rid}", headers=other).status_code == 404
    assert client.get(f"/api/reports/{rid}", headers=owner).status_code == 200


def test_private_evidence_is_never_exposed_to_others(client, db):
    finder = register(client, "f6@example.com", "finder")
    owner = register(client, "o6@example.com", "owner")
    evidence = '[{"question": "What is printed inside the coin pocket?", "answer": "blue fox sticker"}]'
    rid = post_report(client, finder, FOUND_FORM, evidence=evidence).json()["id"]
    assert client.get(f"/api/reports/{rid}/private-evidence", headers=owner).status_code == 404
    mine = client.get(f"/api/reports/{rid}/private-evidence", headers=finder).json()
    assert mine[0]["question"].startswith("What is printed")
    detail = client.get(f"/api/reports/{rid}", headers=finder).text
    assert "blue" not in detail and "fox" not in detail
    row = db.scalar(select(PrivateEvidence).where(PrivateEvidence.report_id == rid))
    assert "blue" not in str(row.token_hashes) and row.salt


def test_unsafe_private_question_is_rejected(client):
    finder = register(client, "f7@example.com", "finder")
    evidence = '[{"question": "Is it the blue fox sticker?", "answer": "blue fox sticker"}]'
    assert post_report(client, finder, FOUND_FORM, evidence=evidence).status_code == 422


def test_full_verification_and_recovery_workflow(client, db):
    finder = register(client, "finder-flow@example.com", "finder")
    owner = register(client, "owner-flow@example.com", "owner")
    evidence = '[{"question": "What is printed inside the coin pocket?", "answer": "blue fox sticker"}]'
    found_id = post_report(client, finder, FOUND_FORM, evidence=evidence).json()["id"]
    lost_id = post_report(client, owner, LOST_FORM).json()["id"]
    admin = login_admin(client)
    for rid in (found_id, lost_id):
        assert client.post(f"/api/admin/reports/{rid}/review", json={"decision": "approve", "note": ""},
                           headers=admin).status_code == 200

    run = client.post(f"/api/reports/{lost_id}/matches/run", headers=owner)
    assert run.status_code == 200, run.text
    matches = run.json()["matches"]
    assert matches and matches[0]["found_item"]["id"] == found_id
    assert matches[0]["scoring_source"] == "baseline"
    assert "private" not in str(matches[0]).lower()
    match_id = matches[0]["id"]

    claim = client.post(f"/api/matches/{match_id}/claims", headers=owner,
                        json={"statement": "It is a black Fossil wallet with a scratch on one corner."})
    assert claim.status_code == 201, claim.text
    claim_id = claim.json()["id"]
    check_id = claim.json()["questions"][0]["check_id"]
    assert claim.json()["questions"][0]["question"].startswith("What is printed")
    assert "answered" in claim.json()["questions"][0]

    # Staff cannot approve before the claimant has answered
    early = client.post(f"/api/admin/claims/{claim_id}/decision", json={"decision": "approve", "note": "ok"},
                        headers=admin)
    assert early.status_code == 409

    # Claimant's own timeline is sanitised
    timeline = client.get(f"/api/claims/{claim_id}/timeline", headers=owner).json()
    assert timeline and all(set(e["detail"]) == {"message"} for e in timeline)

    ans = client.post(f"/api/claims/{claim_id}/answers", headers=owner,
                      json={"answers": {str(check_id): "red dragon keyring"}})
    assert ans.status_code == 200, ans.text
    # The claimant sees only that it was answered, never pass/fail or scores
    assert "result" not in ans.text and "score" not in ans.text
    assert ans.json()["status"] in ("awaiting_admin_review", "escalated")

    decided = client.post(f"/api/admin/claims/{claim_id}/decision",
                          json={"decision": "approve", "note": "Checked ID; wrong answer noted."}, headers=admin)
    assert decided.status_code == 200, decided.text
    code = decided.json()["recovery_code"]
    assert len(code.replace("-", "")) == 12

    stored = db.scalar(select(RecoveryCode).where(RecoveryCode.claim_id == claim_id))
    assert code not in stored.code_hash

    wrong = client.post("/api/recoveries/confirm", headers=admin, json={"claim_id": claim_id, "code": "ZZZZZZ-ZZZZZZ"})
    assert wrong.status_code == 400
    ok = client.post("/api/recoveries/confirm", headers=admin, json={"claim_id": claim_id, "code": code.lower()})
    assert ok.status_code == 200, ok.text
    assert ok.json()["status"] == "recovered"
    again = client.post("/api/recoveries/confirm", headers=admin, json={"claim_id": claim_id, "code": code})
    assert again.status_code in (400, 409)  # one-time: code consumed and claim no longer approved


def test_expired_recovery_code_is_refused(client, db):
    finder = register(client, "fe@example.com", "finder")
    owner = register(client, "oe@example.com", "owner")
    evidence = '[{"question": "What is printed inside the coin pocket?", "answer": "blue fox sticker"}]'
    found_id = post_report(client, finder, FOUND_FORM, evidence=evidence).json()["id"]
    lost_id = post_report(client, owner, LOST_FORM).json()["id"]
    admin = login_admin(client)
    for rid in (found_id, lost_id):
        client.post(f"/api/admin/reports/{rid}/review", json={"decision": "approve", "note": ""}, headers=admin)
    match_id = client.post(f"/api/reports/{lost_id}/matches/run", headers=owner).json()["matches"][0]["id"]
    claim = client.post(f"/api/matches/{match_id}/claims", headers=owner,
                        json={"statement": "Black Fossil wallet with a scratch"}).json()
    client.post(f"/api/claims/{claim['id']}/answers", headers=owner,
                json={"answers": {str(claim["questions"][0]["check_id"]): "wrong answer"}})
    decided = client.post(f"/api/admin/claims/{claim['id']}/decision",
                          json={"decision": "approve", "note": "Verified in person."}, headers=admin)
    assert decided.status_code == 200, decided.text
    rc = db.scalar(select(RecoveryCode).where(RecoveryCode.claim_id == claim["id"]))
    from datetime import timedelta

    from backend.app.timeutil import utcnow
    rc.expires_at = utcnow() - timedelta(minutes=1)
    db.commit()
    r = client.post("/api/recoveries/confirm", headers=admin,
                    json={"claim_id": claim["id"], "code": "AAAAAA-AAAAAA"})
    assert r.status_code == 400 and "expired" in r.text


def test_owner_cannot_reach_admin_or_other_claims(client):
    owner = register(client, "ao@example.com", "owner")
    assert client.get("/api/admin/dashboard", headers=owner).status_code == 403
    assert client.get("/api/admin/agent-events", headers=owner).status_code == 403
    assert client.get("/api/claims/999", headers=owner).status_code == 404


def test_notifications_are_scoped_to_user(client):
    owner = register(client, "nn@example.com", "owner")
    other = register(client, "nm@example.com", "owner")
    rid = post_report(client, owner, LOST_FORM).json()["id"]
    assert client.get("/api/notifications", headers=other).json() == []
    assert rid
