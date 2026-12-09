# ANVIS AI — Complete Project Audit

**Audit Date:** 2026-12-09  
**Audited Codebase:** `c:\Users\haris\Downloads\ANVIS-AI\ANVIS-AI\`

> **Workspace Layout Note:** The parent folder `c:\Users\haris\Downloads\ANVIS-AI\` contains an earlier minimal 1-file starter (`backend/main.py`, `frontend/src/App.tsx`), while the full 104-file ANVIS AI codebase resides in `c:\Users\haris\Downloads\ANVIS-AI\ANVIS-AI\`. All audit findings and implementation work target the full codebase in `c:\Users\haris\Downloads\ANVIS-AI\ANVIS-AI\` while preserving parent files untouched.

---

## 1. Executive Summary

ANVIS AI already has a solid architectural skeleton: FastAPI routers, 16 SQLAlchemy models, JWT + bcrypt RBAC, magic-byte validated uploads, salted HMAC private verification evidence, deterministic baseline matching, a 10-agent scaffold, and 15 React/TypeScript pages.

However, **critical AI, infrastructure, backend, and frontend workflow gaps** remain before the application is functionally complete:

1. **Deep Learning & Matching:**
   - `ClipVisualEncoder` exists in `intelligence/visual.py` but is disabled by default (`VISUAL_MODEL_ENABLED=false`) and `open_clip_torch` / `torch` are not in `backend/requirements.txt`.
   - **Sentence-Transformers** semantic text encoder is not implemented (`runtime.py` hardcodes `"token-jaccard"` fallback).
   - **Multimodal Fusion Model** (`TorchFusionModel` in `intelligence/scoring.py`) is an empty TorchScript wrapper with no shipped model weights, no training pipeline, and no checkpoint manager.
   - **Graph Neural Network (GNN)** is not implemented (`agents/graph.py` computes 3 heuristic counts and is not even called by `backend/`).
   - `backend/app/services/matching.py` only inspects the **first** uploaded photo per report (`MediaFile`), ignoring additional photos.
   - `item_features` table exists in `models.py` but is never written to or read.

2. **LangGraph & Agent Orchestration:**
   - `agents/supervisor.py` is purely procedural Python (`Supervisor.open_investigation`, `Supervisor.evaluate`).
   - `VisionAgent`, `DescriptionAgent`, `LocationTimeAgent`, and `GraphAgent` are **dead code** (never imported or invoked by `backend/`).
   - `langgraph` is not installed or wired into the matching/investigation pipeline.

3. **Backend API & Business Logic Gaps:**
   - **No User Profile Management** endpoints (`GET / PATCH /api/profile`, password change).
   - **No Item Status Management** endpoint for reporters/admins (e.g., closing/marking a report resolved/withdrawn) or full admin item management list/search.
   - **Broken Finder Notification & Recovery Access:** `open_claim()` notifies the finder with link `/app/reports/{found.id}` (which has no route in `App.tsx`), and `GET /api/claims/{id}` returns `404` for finders because `_visible_claim()` only allows `claimant_id == user.id` or `admin` — blocking finders from opening `Recovery.tsx` even though `POST /api/recoveries/confirm` allows finders!
   - **Private Evidence Cap Inconsistency:** `POST /api/reports/{report_id}/private-evidence` does not enforce the 5-question limit enforced during `POST /api/reports`.
   - **No structured application logging** configured across backend/ML/agents.

4. **Database & Infrastructure Gaps:**
   - **Alembic** is not configured (`Base.metadata.create_all` runs in `lifespan`).
   - **PostgreSQL** (`psycopg[binary]`) is in requirements and `docker-compose.yml`, but has no dedicated connection pooling/transaction helpers, pgvector/embedding storage, or PostgreSQL integration tests.
   - **Redis** is missing (`backend/app/ratelimit.py` uses an in-memory `defaultdict(deque)` that leaks keys and cannot scale across instances; no shared cache).
   - **Google Cloud Storage (GCS)** is missing (`backend/app/services/media.py` writes only to local disk `UPLOAD_DIR`, with no object metadata or deletion).
   - **Docker / Compose:** `docker-compose.yml` lacks a Redis service and health checks on the API; `Dockerfile` does not include Alembic/ML/infra dependencies.
   - **Local Machine Constraints:** `docker`, `psql`, `redis-server`, and `gcloud` CLI/daemons are not installed on this host, so live external daemon execution (Docker Compose, remote GCS, live Postgres/Redis servers) must be tested with local fakes/mocks or documented as blocked by missing local daemons/credentials while ensuring the real production drivers and configs are fully implemented.

5. **Frontend Functional Bugs & Missing Pages:**
   - **Critical Workflow Deadlock (`Verify.tsx`):** When a found item has 0 private verification questions, `Verify.tsx` hides the Submit button, leaving the claim permanently stuck in `status="investigating"` and unable to be approved by staff.
   - **Uncaught `RangeError` (`ReportForm.tsx`):** `new Date(form.occurred_at).toISOString()` runs outside `try/catch` when `occurred_at` is empty despite `noValidate`.
   - **Admin Report Queue (`Admin.tsx`):** Shows only title, type, and location — hiding description, category, color, brand, marks, and uploaded photos.
   - **ClaimDetail (`ClaimDetail.tsx`):** Keeps `<Decision />` mounted even when `claim.status === "approved"` and lacks a link to `/app/claims/{id}/recovery`.
   - **Hardcoded `DemoBanner`:** Unconditionally displayed on every authenticated view.
   - **Missing Screens:** Report Details (`/app/reports/:id` including existing private questions & photos), Match Details (`/app/matches/:id` + full component breakdown/contradictions in `MatchResults.tsx`), User Profile (`/app/profile`), Admin Item Management (`/app/admin/items`), and Application Settings (`/app/settings`).
   - **Browse Filters (`Browse.tsx`):** Location filter input is not wired to `GET /api/reports?location=`.
   - **Role Navigation (`Layout.tsx`):** Shows "My claims" to `finder` and `admin` roles who never submit claims; blocks `admin` on `/app/reports/:id/matches`.

---

## 2. File-by-File Inventory

| Subsystem | Files | Current State |
|---|---|---|
| `intelligence/` | `visual.py`, `text.py`, `attributes.py`, `features.py`, `scoring.py`, `evidence.py`, `pipeline.py`, `__init__.py` | Baseline heuristic pipeline works; `ClipVisualEncoder` disabled; `TorchFusionModel` has no weights/training; Sentence-Transformers & GNN missing |
| `agents/` | `base.py`, `supervisor.py`, `investigation.py`, `verification.py`, `critic.py`, `matching.py`, `recovery.py`, `vision.py`, `description.py`, `location_time.py`, `graph.py`, `__init__.py` | `Supervisor`/`Investigation`/`Verification`/`Critic`/`Matching`/`Recovery` wired; `Vision`/`Description`/`LocationTime`/`Graph` dead code; no LangGraph |
| `backend/app/routers/` | `system.py`, `auth.py`, `reports.py`, `matches.py`, `claims.py`, `recovery.py`, `notifications.py`, `admin.py` | 32 endpoints working; missing profile, report status/update, media delete, admin items, settings/health checks |
| `backend/app/services/` | `audit.py`, `bootstrap.py`, `claims.py`, `matching.py`, `media.py`, `recovery.py`, `reports.py`, `runtime.py`, `seed.py` | Local disk media, in-memory rate limiting, `item_features` unused, single-image matching |
| `backend/app/` | `config.py`, `db.py`, `deps.py`, `main.py`, `models.py`, `ratelimit.py`, `schemas.py`, `security.py`, `serializers.py`, `timeutil.py` | 16 SQLAlchemy tables without `relationship()` definitions; no Alembic; no Redis |
| `frontend/src/pages/` | `Landing`, `Auth`, `Dashboard`, `ReportForm`, `MyReports`, `Browse`, `MatchResults`, `Claims`, `ClaimDetail`, `Verify`, `Recovery`, `Notifications`, `Admin`, `AgentTimeline`, `Evaluation` | 15 pages; dark neon AI-generated styling; missing ReportDetail, MatchDetail, Profile, AdminItems, Settings; several functional bugs |
| `tests/` | `conftest.py`, `test_api.py`, `test_intelligence.py` | Good baseline API + unit tests (not yet run in this audit); missing DL, LangGraph, Redis, Alembic, Postgres, frontend, E2E tests |
| Infra & Docs | `Dockerfile`, `docker-compose.yml`, `.env.example`, `docs/*.md` | Docs accurate; compose lacks Redis & healthchecks; no Alembic dir |

---

## 3. Execution Plan

1. **Phase 1 (Complete):** Audit codebase and produce `PROJECT_AUDIT.md`.
2. **Phase 2:** Install ML/LangGraph/infra dependencies and implement real Deep Learning (`ClipVisualEncoder`, `SentenceTransformerTextEncoder`, `MultimodalFusionNet` + training & evaluation & checkpoint management, `PairwiseGraphGNN` + graph feature extraction, `ModelEvaluation`) + LangGraph Supervisor workflow integrating all agents (`Vision`, `Description`, `LocationTime`, `Graph`, `Matching`, `Investigation`, `Verification`, `Critic`, `Recovery`).
3. **Phase 3:** Complete Backend APIs (profile, item status/management, media deletion, admin item management, structured logging, notification/claim/recovery fixes) and Database/Infra (SQLAlchemy relationships/indexes, Alembic migrations, Redis rate limiter & cache with clean fallback, GCS storage backend with local fallback, Docker/Compose/Cloud Run).
4. **Phase 4:** Complete all Frontend functional pages and fix all workflow bugs (including ReportDetail, MatchDetail, Profile, AdminItems, Settings, Verify 0-question fix, Finder recovery access, DemoBanner gating, responsive checks).
5. **Phase 5:** Run comprehensive automated test suite (backend unit, API integration, DL models, LangGraph, Redis, Alembic, PostgreSQL schema/migration, frontend build/typecheck/tests, E2E) and produce `FUNCTIONALITY_COMPLETION_REPORT.md`.
6. **Phase 6:** Only after the Functionality Completion Gate is passed, perform the full SaaS UI/UX redesign (Linear/Stripe/Airbnb/Notion/Apple-inspired light/clean or refined neutral editorial aesthetic, reusable design system, photographic comparison matching view).
7. **Phase 7:** Full post-redesign QA across backend, frontend, mobile responsiveness, browser console, and regression tests, and write `FINAL_PROJECT_REPORT.md`.
