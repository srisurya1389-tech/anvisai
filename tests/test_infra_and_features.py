"""Tests for profile, item management, 0-question claims, finder recovery, Redis, GCS, Alembic, and security."""
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
from sqlalchemy import create_engine, inspect

from backend.app.cache import SharedCache
from backend.app.ratelimit import RateLimiter
from backend.app.services.storage import GCSStorageBackend, LocalStorageBackend

from .conftest import PASSWORD, login_admin, png_bytes, register
from .test_api import FOUND_FORM, LOST_FORM, post_report


def test_profile_update_and_password_change(client):
    h = register(client, "prof@example.com", "owner")
    prof = client.get("/api/profile", headers=h)
    assert prof.status_code == 200
    assert prof.json()["email"] == "prof@example.com"

    upd = client.patch("/api/profile", headers=h, json={"full_name": "Updated Owner", "email": "prof2@example.com"})
    assert upd.status_code == 200
    assert upd.json()["full_name"] == "Updated Owner"
    assert upd.json()["email"] == "prof2@example.com"

    bad_pw = client.post("/api/profile/password", headers=h, json={"current_password": "wrong", "new_password": "NewPassword!99"})
    assert bad_pw.status_code == 400

    ok_pw = client.post("/api/profile/password", headers=h, json={"current_password": PASSWORD, "new_password": "NewPassword!99"})
    assert ok_pw.status_code == 200

    login_old = client.post("/api/auth/login", json={"email": "prof2@example.com", "password": PASSWORD})
    assert login_old.status_code == 401
    login_new = client.post("/api/auth/login", json={"email": "prof2@example.com", "password": "NewPassword!99"})
    assert login_new.status_code == 200


def test_report_update_media_delete_and_private_evidence_cap(client):
    finder = register(client, "rep-f@example.com", "finder")
    res = post_report(client, finder, FOUND_FORM)
    assert res.status_code == 201
    rid = res.json()["id"]
    media_id = res.json()["media"][0]["id"]
    assert res.json()["features"]  # ItemFeature persisted via DescriptionAgent

    # Add up to 5 private questions; 6th must fail with 422
    for i in range(5):
        r = client.post(
            f"/api/reports/{rid}/private-evidence",
            headers=finder,
            json={"question": f"What unique mark #{i} is inside?", "answer": f"secretmark{i}"},
        )
        assert r.status_code == 201
    r6 = client.post(
        f"/api/reports/{rid}/private-evidence",
        headers=finder,
        json={"question": "Extra question 6?", "answer": "extraanswer6"},
    )
    assert r6.status_code == 422

    # Add & delete media, update report metadata & close
    add_m = client.post(
        f"/api/reports/{rid}/media",
        headers=finder,
        files=[("files", ("extra.png", png_bytes((90, 90, 90)), "image/png"))],
    )
    assert add_m.status_code == 201
    assert len(add_m.json()["media"]) == 2
    assert client.delete(f"/api/reports/{rid}/media/{media_id}", headers=finder).status_code == 200

    upd = client.patch(f"/api/reports/{rid}", headers=finder, json={"title": "Updated black wallet", "status": "closed"})
    assert upd.status_code == 200
    assert upd.json()["title"] == "Updated black wallet"
    assert upd.json()["status"] == "closed"


def test_zero_question_claim_and_finder_recovery_flow(client):
    finder = register(client, "zf@example.com", "finder")
    owner = register(client, "zo@example.com", "owner")
    found_id = post_report(client, finder, FOUND_FORM, evidence="[]").json()["id"]
    lost_id = post_report(client, owner, LOST_FORM).json()["id"]
    admin = login_admin(client)
    for rid in (found_id, lost_id):
        assert client.post(f"/api/admin/reports/{rid}/review", json={"decision": "approve", "note": ""}, headers=admin).status_code == 200

    match_id = client.post(f"/api/reports/{lost_id}/matches/run", headers=owner).json()["matches"][0]["id"]
    claim = client.post(f"/api/matches/{match_id}/claims", headers=owner, json={"statement": "Black Fossil leather wallet with corner scratch."})
    assert claim.status_code == 201
    cid = claim.json()["id"]
    assert claim.json()["questions"] == []

    # Advance 0-question claim to staff review
    ans = client.post(f"/api/claims/{cid}/answers", headers=owner, json={"answers": {}})
    assert ans.status_code == 200
    assert ans.json()["status"] == "awaiting_admin_review"

    decided = client.post(f"/api/admin/claims/{cid}/decision", headers=admin, json={"decision": "approve", "note": "Verified in person"})
    assert decided.status_code == 200
    code = decided.json()["recovery_code"]

    # Finder can view sanitised claim and confirm recovery
    finder_claims = client.get("/api/claims", headers=finder)
    assert finder_claims.status_code == 200 and len(finder_claims.json()) == 1
    finder_view = client.get(f"/api/claims/{cid}", headers=finder)
    assert finder_view.status_code == 200
    assert finder_view.json()["is_finder_view"] is True
    assert "statement" not in finder_view.json()

    conf = client.post("/api/recoveries/confirm", headers=finder, json={"claim_id": cid, "code": code})
    assert conf.status_code == 200
    assert conf.json()["status"] == "recovered"


def test_admin_items_users_and_model_training(client):
    owner = register(client, "adm-o@example.com", "owner")
    rid = post_report(client, owner, LOST_FORM).json()["id"]
    admin = login_admin(client)

    all_reports = client.get("/api/admin/reports", params={"status": "all"}, headers=admin)
    assert all_reports.status_code == 200 and any(r["id"] == rid for r in all_reports.json())

    upd = client.post(f"/api/admin/reports/{rid}/status", json={"status": "closed", "note": "Resolved"}, headers=admin)
    assert upd.status_code == 200 and upd.json()["status"] == "closed"

    users = client.get("/api/admin/users", headers=admin).json()
    target = next(u for u in users if u["email"] == "adm-o@example.com")
    assert client.patch(f"/api/admin/users/{target['id']}", json={"is_active": False}, headers=admin).status_code == 200
    assert client.get("/api/auth/me", headers=owner).status_code == 401

    tr_f = client.post("/api/admin/models/train-fusion", json={"epochs": 20, "n_queries": 30}, headers=admin)
    assert tr_f.status_code == 200
    assert tr_f.json()["metadata"]["provenance"] == "synthetic_benchmark"

    tr_g = client.post("/api/admin/models/train-gnn", json={"epochs": 20, "n_queries": 30}, headers=admin)
    assert tr_g.status_code == 200


def test_redis_rate_limiter_and_shared_cache_with_fake_redis():
    class FakePipe:
        def __init__(self, store):
            self.store = store
            self.ops = []

        def zremrangebyscore(self, k, mn, mx):
            self.ops.append(("rem", k, mn, mx))

        def zcard(self, k):
            self.ops.append(("card", k))

        def zadd(self, k, mapping):
            self.ops.append(("add", k, mapping))

        def expire(self, k, ttl):
            self.ops.append(("exp", k, ttl))

        def execute(self):
            res = []
            for op in self.ops:
                if op[0] == "rem":
                    z = self.store.setdefault(op[1], {})
                    for m in [k for k, sc in z.items() if op[2] <= sc <= op[3]]:
                        del z[m]
                    res.append(0)
                elif op[0] == "card":
                    res.append(len(self.store.get(op[1], {})))
                elif op[0] == "add":
                    self.store.setdefault(op[1], {}).update(op[2])
                    res.append(1)
                elif op[0] == "exp":
                    res.append(True)
            return res

    class FakeRedis:
        def __init__(self):
            self.kv = {}
            self.zsets = {}

        def ping(self):
            return True

        def get(self, k):
            return self.kv.get(k)

        def setex(self, k, ttl, v):
            self.kv[k] = v

        def delete(self, k):
            self.kv.pop(k, None)
            self.zsets.pop(k, None)

        def pipeline(self):
            return FakePipe(self.zsets)

        def zrem(self, k, member):
            self.zsets.get(k, {}).pop(member, None)

        def scan_iter(self, prefix):
            return [k for k in list(self.zsets) if k.startswith(prefix.rstrip("*"))]

    fake = FakeRedis()
    sc = SharedCache(fake)
    assert sc.backend == "redis"
    sc.set_json("k1", {"ok": True}, ttl_seconds=30)
    assert sc.get_json("k1") == {"ok": True}
    sc.delete("k1")
    assert sc.get_json("k1") is None

    rl = RateLimiter()
    rl.configure(fake)
    assert rl.backend == "redis"
    rl.hit("u:1", 2, 60)
    rl.hit("u:1", 2, 60)
    with pytest.raises(HTTPException) as exc:
        rl.hit("u:1", 2, 60)
    assert exc.value.status_code == 429


def test_local_and_gcs_storage_backends(tmp_path):
    local = LocalStorageBackend(tmp_path)
    obj = local.save("a.png", b"PNGDATA", "image/png")
    assert obj.backend == "local" and local.exists("a.png")
    assert local.read("a.png") == b"PNGDATA"
    assert local.delete("a.png") is True and not local.exists("a.png")

    class FakeBlob:
        def __init__(self, name, store):
            self.name = name
            self.store = store
            self.metadata = {}
            self.content_type = None
            self.size = 0

        def upload_from_string(self, data, content_type=None):
            self.store[self.name] = (data, content_type, dict(self.metadata or {}))
            self.content_type = content_type
            self.size = len(data)

        def exists(self):
            return self.name in self.store

        def download_as_bytes(self):
            return self.store[self.name][0]

        def delete(self):
            self.store.pop(self.name, None)

        def reload(self):
            data, ct, meta = self.store[self.name]
            self.size = len(data)
            self.content_type = ct
            self.metadata = meta

    class FakeBucket:
        def __init__(self, name):
            self.name = name
            self.blobs = {}

        def blob(self, key):
            return FakeBlob(key, self.blobs)

    class FakeGCSClient:
        def bucket(self, name):
            return FakeBucket(name)

    gcs = GCSStorageBackend("test-bucket", "uploads/", client=FakeGCSClient())
    saved = gcs.save("img1.png", b"BYTES", "image/png", metadata={"report_id": "1"})
    assert saved.backend == "gcs" and saved.object_key == "uploads/img1.png"
    assert gcs.read("img1.png") == b"BYTES"
    assert gcs.metadata("img1.png")["metadata"]["report_id"] == "1"
    assert gcs.delete("img1.png") is True and not gcs.exists("img1.png")


def test_alembic_upgrade_downgrade_and_security_headers(tmp_path, monkeypatch, client):
    db_file = tmp_path / "alembic_test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    from backend.app.config import get_settings

    get_settings.cache_clear()
    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    cfg.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "alembic"))
    command.upgrade(cfg, "head")
    eng = create_engine(f"sqlite:///{db_file}")
    tables = set(inspect(eng).get_table_names())
    assert {"users", "reports", "matches", "claims", "recovery_codes", "graph_edges"}.issubset(tables)
    command.downgrade(cfg, "base")
    assert set(inspect(eng).get_table_names()) <= {"alembic_version"}
    command.upgrade(cfg, "head")
    eng.dispose()
    get_settings.cache_clear()

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.headers["X-Content-Type-Options"] == "nosniff"
    assert health.headers["X-Frame-Options"] == "DENY"
    assert health.headers["Referrer-Policy"] == "no-referrer"
