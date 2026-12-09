import io
import os
import tempfile

_TMP = tempfile.mkdtemp(prefix="anvis-test-")
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP}/test.db"
os.environ["UPLOAD_DIR"] = f"{_TMP}/uploads"
os.environ["CHECKPOINTS_DIR"] = f"{_TMP}/checkpoints"
os.environ["RATE_LIMIT_PER_MINUTE"] = "1000"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough-for-hmac-sha256"
os.environ["ADMIN_EMAIL"] = "admin@test.local"
os.environ["ADMIN_PASSWORD"] = "AdminPass123!"
os.environ["VISUAL_MODEL_ENABLED"] = "false"
os.environ["TEXT_MODEL_ENABLED"] = "false"
os.environ["FUSION_MODEL_PATH"] = ""
os.environ["GNN_MODEL_PATH"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from backend.app.db import Base, SessionLocal, engine  # noqa: E402
from backend.app.main import app  # noqa: E402
from backend.app.ratelimit import limiter  # noqa: E402

PASSWORD = "CorrectHorse42!"


def png_bytes(colour=(20, 20, 20), size=(64, 64)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, colour).save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    limiter.reset()
    with TestClient(app) as c:
        yield c


def register(client, email, role):
    r = client.post("/api/auth/register", json={"email": email, "full_name": "Test User",
                                                "password": PASSWORD, "role": role})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def login_admin(client):
    r = client.post("/api/auth/login", json={"email": "admin@test.local", "password": "AdminPass123!"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
