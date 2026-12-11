import os
import threading
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

from .config import _ON_VERCEL, get_settings


class Base(DeclarativeBase):
    pass


_settings = get_settings()
_url = make_url(_settings.database_url)
_backend_name = _url.get_backend_name()
_is_sqlite = _backend_name == "sqlite"
if _is_sqlite and _url.database and _url.database != ":memory:":
    os.makedirs(os.path.dirname(os.path.abspath(_url.database)), exist_ok=True)

_engine_kwargs: dict = {"pool_pre_ping": True}
if _is_sqlite:
    _engine_kwargs["connect_args"] = {"check_same_thread": False, "timeout": 15}
elif _ON_VERCEL:
    _engine_kwargs["poolclass"] = NullPool
else:
    _engine_kwargs["pool_size"] = 10
    _engine_kwargs["max_overflow"] = 20

engine = create_engine(_settings.database_url, **_engine_kwargs)
if _is_sqlite and _url.database != ":memory:":

    @event.listens_for(engine, "connect")
    def _configure_sqlite(dbapi_conn, _connection_record):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA synchronous=NORMAL")
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

_init_lock = threading.Lock()
_initialized = False


def ensure_initialized() -> None:
    """Idempotent table creation + admin bootstrap for both ASGI lifespan and serverless cold starts."""
    global _initialized
    if _initialized:
        return
    with _init_lock:
        if _initialized:
            return
        from . import models  # noqa: F401
        from .services.bootstrap import bootstrap_admin

        s = get_settings()
        Path(s.upload_dir).mkdir(parents=True, exist_ok=True)
        Path(s.checkpoints_dir).mkdir(parents=True, exist_ok=True)
        Base.metadata.create_all(bind=engine)
        with SessionLocal() as db:
            bootstrap_admin(db)
        _initialized = True


def reset_initialized() -> None:
    global _initialized
    with _init_lock:
        _initialized = False


def get_db():
    ensure_initialized()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def transaction(db: Session):
    """Explicit transactional boundary with automatic rollback on failure."""
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise


def database_health() -> dict:
    try:
        ensure_initialized()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"ok": True, "dialect": _backend_name}
    except Exception as exc:
        return {"ok": False, "dialect": _backend_name, "error": type(exc).__name__}
