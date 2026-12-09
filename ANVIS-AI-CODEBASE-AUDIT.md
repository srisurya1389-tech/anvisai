# ANVIS AI — Codebase Audit

**Project:** ANVIS AI — Autonomous Multimodal Lost & Found Investigation Network  
**Scope:** Full independent source inspection and optimization inside `c:\Users\haris\Downloads\ANVIS-AI\ANVIS-AI`  
**Note:** Official hackathon evaluation has not been run yet. This report documents observed source state, concrete weaknesses identified, implemented fixes, and remaining honest limitations without fabricated scores.

---

## 1. Existing Architecture Overview

| Layer | Technology & Entry Points | Current Implementation State |
| :--- | :--- | :--- |
| **Backend API** | FastAPI (`backend/app/main.py`), 9 routers under `/api` | Auth, profile, reports, matches, claims, recovery, notifications, admin, system health |
| **Database & ORM** | SQLAlchemy 2.x (`backend/app/models.py`, `db.py`) + Alembic (`alembic/`) | 13 ORM tables with explicit foreign keys and composite indexes; initial Alembic migration (`dba0175de6b3`) supporting upgrade/downgrade |
| **Caching & Rate Limiting** | Redis / in-memory fallback (`backend/app/cache.py`, `ratelimit.py`) | Sliding-window rate limiter (Redis ZSET or bounded in-memory deque) and JSON TTL cache |
| **Storage** | `LocalStorageBackend` and `GCSStorageBackend` (`backend/app/services/storage.py`) | Content-type magic-byte validation, SHA-256 digest tracking, metadata support |
| **AI & Deep Learning** | `backend/intelligence/` (`visual.py`, `text.py`, `attributes.py`, `features.py`, `scoring.py`, `gnn.py`, `pipeline.py`, `discovery.py`, `training.py`, `evaluation.py`, `checkpoints.py`) | OpenCLIP visual + cross-modal encoder (with average-hash/colour-histogram fallback), Sentence-Transformers encoder (with synonym-normalized token Jaccard fallback), PyTorch `MultimodalFusionNet` MLP, PyTorch 2-layer `LostFoundGNN` (with deterministic graph overlap fallback) |
| **Agent Orchestration** | LangGraph `StateGraph` (`backend/agents/langgraph_workflow.py`, `supervisor.py`) | `MatchingSupervisorGraph` (`vision_analysis -> description_analysis -> location_time_analysis -> graph_intelligence -> multimodal_matching -> final_ranking`) and `ClaimSupervisorGraph` (`open` -> `investigation_node`; `evaluate` -> `verification_node -> critic_node -> supervisor_route`) |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Three.js (`frontend/src/`) | 20 application routes, JWT Bearer auth context, accessible blob image loader (`AuthImage.tsx`), 3D topology preview (`NetworkScene3D.tsx`) |
| **Deployment** | `vercel.json`, `Dockerfile`, `docker-compose.yml`, `alembic.ini` | Vercel multi-service config (`backend` Python FastAPI + `frontend` Vite), PostgreSQL 16 + Redis 7 Compose stack |

---

## 2. Weaknesses Discovered During Source Audit

1. **N+1 Database Queries in List Serializers (`backend/app/serializers.py`):**
   - `report_out` previously ran per-report queries for `Location`, `MediaFile`, `ItemFeature`, `PrivateEvidence` count, active `Claim`, and `User`, causing O(N) extra round-trips on `/api/reports`, `/api/reports/mine`, and `/api/admin/reports`.
2. **Full-Table Graph Scan & Per-Candidate Loops in Matching (`backend/app/services/matching.py`):**
   - `run_matching` executed `select(GraphEdge)` across the entire table, queried `MediaFile` and `Location` per candidate, and flushed `Match` rows one by one inside the scoring loop.
3. **Naive Active Evidence Discovery Engine (`backend/agents/investigation.py`):**
   - `InvestigationAgent` only checked basic colour/brand/number omission from `claimant_statement` and returned `private_checks` in insertion order without category-specific evidence blueprints, match-modality awareness, or diagnostic question ranking.
4. **Unused `marks` Dimension & Lack of Plural Normalisation (`backend/intelligence/attributes.py`, `text.py`, `evidence.py`):**
   - `extract_attributes` extracted `marks` (`scratch`, `dent`, `sticker`, etc.), but `attribute_similarity` ignored `marks` completely, and minor plural differences (`stickers` vs `sticker`, `scratches` vs `scratch`) caused avoidable mismatches.
5. **Offline Model Startup Stall (`backend/intelligence/text.py`):**
   - `SentenceTransformerTextEncoder` defaulted directly to online Hub resolution, triggering up to ~90s of HTTP retry backoff in offline/sandbox environments even when the model weights were already cached locally.
6. **Backend Integrity & Validation Edge Cases:**
   - Concurrent claims against an open found item lacked an atomic conditional update guard in `open_claim`.
   - `delete_private_question` could trigger a `500 IntegrityError` if a `VerificationCheck` already referenced that `PrivateEvidence` row.
   - Whitespace-only strings bypassed Pydantic `min_length` constraints on registration, reports, claims, and private questions.
   - `browse_found` and `admin.review_queue` did not escape SQL `LIKE` wildcards (`%`, `_`).
   - `create_report` could leave orphaned image files in storage if an error occurred before commit.
   - `update_report` dropped standalone `zone` edits and reset cached `text_embedding_json` on status-only toggles.
   - `admin.audit_log` and `admin.agent_events` lacked a lower bound (`ge=1`) on `limit`.
7. **Frontend Performance & Accessibility Gaps:**
   - `App.tsx` imported all 20 routes eagerly into the main JS chunk (`335.82 kB`).
   - `Browse.tsx` issued API requests on every keystroke without debounce or `AbortController`.
   - `AuthImage.tsx` stayed stuck on `"Loading image…"` on network/auth failure instead of displaying an error state.
   - `Verify.tsx`, `Recovery.tsx`, and `Profile.tsx` rendered nothing while loading (`!claim` / `!profile` returned `<ErrorText message={null} />`).
   - `ReportDetail.tsx` edit, media upload, and private-question inputs lacked associated `<label htmlFor>` elements.
   - `Layout.tsx` lacked a skip-to-content link, `aria-expanded` / `aria-controls` on mobile nav, and `Escape` dismissal.
   - `NetworkScene3D.tsx` animated unconditionally even when `prefers-reduced-motion: reduce` was active or the canvas was scrolled off-screen.
   - `SignalMeter` lacked `role="progressbar"` semantics, and `ink-subtle` (`#71717A`) fell slightly below 4.5:1 contrast on `#F4F4F5` subtle surfaces.

---

## 3. Code Quality Improvements Implemented

- **Batch Prefetching & Query Optimization:** Added `reports_out`, `matches_out`, and `claims_out` batch serializers in `backend/app/serializers.py` plus bulk `db.add_all()` trace insertion in `backend/app/services/audit.py`; scoped `run_matching` graph loading in `backend/app/services/matching.py` to the 2-hop neighborhood around the lost and candidate reports with batched `MediaFile`, `Location`, `Match`, and `GraphEdge` lookups plus a single `db.flush()`.
- **Offline-First Cached Model Loading:** Updated `SentenceTransformerTextEncoder` (`backend/intelligence/text.py`) to attempt `local_files_only=True` before network Hub requests.
- **Active Evidence Discovery Module:** Created `backend/intelligence/discovery.py` (`CATEGORY_EVIDENCE_SCHEMA`, `_score_question_diagnostic_value`, `discover_evidence`), integrated across `InvestigationAgent`, `ClaimSupervisorGraph`, `Supervisor`, `services/claims.py`, and `ClaimDetail.tsx`.
- **NLP / Attribute Precision:** Added light inflection normalization (`_singularise`), alphanumeric serial patterns, expanded `BRANDS` / `MARK_WORDS`, and scored `marks` similarity in `attributes.py` and `text.py`.
- **Concurrency & FK Safety:** Used atomic conditional `UPDATE reports SET status='under_investigation' WHERE ... AND status='open'` in `open_claim`, tracked `competing_claims_same_item` in `CriticAgent`, guarded `delete_private_question` against `VerificationCheck` FK references (`409 Conflict`), and rolled back stored media files if `create_report` fails before commit.
- **Strict Input & Query Validation:** Enforced non-blank `.strip()` validators and password complexity checks in `backend/app/schemas.py`, LIKE wildcard escaping and category validation in `reports.py` and `admin.py`, strict `check_id` validation in `claims.py`, and `Query(200, ge=1, le=500)` bounds on admin list endpoints.
- **Frontend Modularity, Performance & Accessibility:** Added route-level `React.lazy` splitting (`App.tsx`), debounced `AbortController` filtering (`Browse.tsx`), accessible `LoadingState` & `SignalMeter` ARIA progressbars (`ui.tsx`), failure state in `AuthImage.tsx`, skip link / `Escape` key / `aria-expanded` (`Layout.tsx`), reduced-motion & `IntersectionObserver` pausing (`NetworkScene3D.tsx`), explicit `<label>`/`aria-label` bindings (`ReportDetail.tsx`, `AdminItems.tsx`), updated [README.md](file:///c:/Users/haris/Downloads/ANVIS-AI/ANVIS-AI/README.md) layout & model notes, and `#63636B` subtle ink token (`tailwind.config.js`).

---

## 4. Remaining Limitations & Honest Disclosures

- **Model Training Provenance:** `train_fusion_model` and `train_synthetic_gnn` train PyTorch networks (`MultimodalFusionNet`, `LostFoundGNN`) on reproducible **synthetic benchmarks** because this repository does not contain an annotated real-world Lost & Found outcome dataset. When no checkpoint is loaded, scoring transparently uses weighted baseline / deterministic graph overlap (`"mode": "fallback"`).
- **Private Evidence Matching:** Private verification answers are hashed per-token with per-record salt + HMAC-SHA256 (`evidence.py`); semantic paraphrasing beyond normalized token overlap requires human staff review, which is why AI never approves claims automatically.
- **Unverified Runtime Targets:** Docker/Compose (`docker` binary unavailable on this workstation) and live PostgreSQL / Google Cloud Storage / Vercel cloud deployments were verified structurally or with unit fakes/simulations rather than live cloud credentials.
