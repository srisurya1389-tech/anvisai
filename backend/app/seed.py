"""Demo data. Run:  python -m backend.app.seed  (from repo root, see README).

Creates clearly labelled [DEMO] accounts and items. Demo passwords come from
DEMO_PASSWORD and must never be used in production.
"""
import io
import json
import os
from datetime import datetime

from PIL import Image
from sqlalchemy import select

from .db import Base, SessionLocal, engine
from .models import Location, Report, User
from .security import hash_password
from .services.evidence import add_private_evidence
from .services.matching import ensure_graph_links, persist_item_features, run_matching
from .services.media import store_media
from .services.runtime import get_runtime
from .timeutil import utcnow


def _png(colour) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (96, 96), colour).save(buf, format="PNG")
    return buf.getvalue()


def _user(db, email, name, role, password):
    u = db.scalar(select(User).where(User.email == email))
    if u is None:
        u = User(email=email, full_name=name, role=role, password_hash=hash_password(password))
        db.add(u)
        db.flush()
    return u


def _report(db, reporter, rtype, title, desc, category, color, brand, marks, loc_name, zone, when):
    loc = db.scalar(select(Location).where(Location.name == loc_name))
    if loc is None:
        loc = Location(name=loc_name, zone=zone)
        db.add(loc)
        db.flush()
    r = Report(reporter_id=reporter.id, report_type=rtype, title=title, description=desc, category=category,
               color=color, brand=brand, distinctive_marks=marks, location_id=loc.id, location_text=loc_name,
               occurred_at=when, status="pending_review", created_at=utcnow())
    db.add(r)
    db.flush()
    return r


def main() -> None:
    password = os.environ.get("DEMO_PASSWORD", "DemoPassword!2026")
    if len(password) < 10:
        raise SystemExit("DEMO_PASSWORD must be at least 10 characters")
    Base.metadata.create_all(bind=engine)
    runtime = get_runtime()
    with SessionLocal() as db:
        owner = _user(db, "owner@demo.anvis", "[DEMO] Priya Owner", "owner", password)
        finder = _user(db, "finder@demo.anvis", "[DEMO] Arjun Finder", "finder", password)
        admin = _user(db, "admin@demo.anvis", "[DEMO] Staff Admin", "admin", password)
        db.commit()
        if db.scalar(select(Report).where(Report.title.like("[DEMO]%"))):
            print("Demo data already present; nothing changed.")
            return

        found = _report(db, finder, "found", "[DEMO] Black leather wallet",
                        "Black leather wallet with a card slot, found on a bench near the entrance.",
                        "wallets_cards", "black", "Fossil", "small scratch on the corner",
                        "Central Library", "north", datetime(2025, 1, 11, 10, 0))
        db.flush()
        store_media(db, found.id, _png((25, 25, 25)), "image/png")
        add_private_evidence(db, found.id, "What is printed inside the coin pocket?",
                             "blue fox sticker", runtime.secret)
        ensure_graph_links(db, found)
        persist_item_features(db, found)

        found2 = _report(db, finder, "found", "[DEMO] Red water bottle",
                         "Red steel water bottle with a dent near the lid, found in a lecture hall.",
                         "water_bottle", "red", "", "dent near the lid",
                         "Engineering Block", "south", datetime(2025, 1, 12, 15, 0))
        db.flush()
        store_media(db, found2.id, _png((220, 30, 30)), "image/png")
        ensure_graph_links(db, found2)
        persist_item_features(db, found2)

        lost = _report(db, owner, "lost", "[DEMO] Lost black wallet",
                       "My black leather wallet by Fossil went missing after the library visit.",
                       "wallets_cards", "black", "Fossil", "", "Central Library", "north",
                       datetime(2025, 1, 10, 9, 0))
        db.flush()
        store_media(db, lost.id, _png((30, 30, 30)), "image/png")
        ensure_graph_links(db, lost)
        persist_item_features(db, lost)
        for r in (found, found2, lost):
            r.status = "open"
            r.reviewed_by, r.reviewed_at = admin.id, utcnow()
            r.review_note = "Approved for demo"
        db.commit()
        matches = run_matching(db, lost, runtime, owner.id)
        print(f"Demo data created. {len(matches)} candidate match(es) for '[DEMO] Lost black wallet'.")
        print(json.dumps({"owner": owner.email, "finder": finder.email, "admin": admin.email,
                          "password_env": "DEMO_PASSWORD"}, indent=2))


if __name__ == "__main__":
    main()
