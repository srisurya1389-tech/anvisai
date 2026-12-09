# ANVIS AI — Final Project Report

**Project:** ANVIS AI — Autonomous Multimodal Lost & Found Investigation & Recovery Platform  
**Completed:** 2026-12-09  
**Workspace Path:** `c:\Users\haris\Downloads\ANVIS-AI\ANVIS-AI\`

---

## 1. Final Architecture

ANVIS AI is structured as a three-tier multimodal investigation and human-verified property recovery system:

1. **Intelligence Layer (`intelligence/`):**
   - **Visual Embeddings (`visual.py`):** OpenCLIP (`ViT-B-32`, `laion2b_s34b_b79k`) 512-dim L2-normalized embeddings + 64-bin RGB colour histogram & average hash (`FallbackVisualEncoder`), multi-image similarity (`multi_image_similarity`), and cross-modal text-to-image similarity (`cross_modal_similarity`).
   - **Semantic Text Embeddings (`text.py`):** Sentence-Transformers (`all-MiniLM-L6-v2`, 384-dim) semantic similarity blended with canonical token overlap, with deterministic Jaccard + synonym fallback (`FallbackTextEncoder`).
   - **Structured Attributes & Compatibility (`attributes.py`, `features.py`):** Colour/brand/serial-digit/mark extraction with contradiction detection, category-family compatibility, location/zone compatibility, and temporal plausibility scoring.
   - **Graph Neural Network (`gnn.py`):** 2-layer PyTorch GraphSAGE-style message-passing network (`LostFoundGNN`) over the heterogeneous `report <-> location <-> event` graph with pairwise link prediction.
   - **Multimodal Fusion, Training, Evaluation & Checkpointing (`scoring.py`, `training.py`, `evaluation.py`, `checkpoints.py`):** 7-feature PyTorch `MultimodalFusionNet` (`visual`, `text`, `category`, `location`, `time`, `attributes`, `graph`), reproducible synthetic benchmark trainer (`synthetic_benchmark` provenance), scikit-learn ranking/classification evaluator (`roc_auc`, `pr_auc`, `f1`, `accuracy`, `brier_score`, `mrr`, `recall@1`, `recall@5`), and versioned `.pt` + `.meta.json` checkpoint management.

2. **LangGraph Multi-Agent Orchestration (`agents/`):**
   - **Matching Supervisor Graph (`agents/langgraph_workflow.py`):** Compiled `StateGraph` sequentially executing `vision_analysis` (`VisionAgent`) → `description_analysis` (`DescriptionAgent`) → `location_time_analysis` (`LocationTimeAgent`) → `graph_intelligence` (`GraphAgent` + `LostFoundGNN`) → `multimodal_matching` (`MatchingAgent`) → `final_ranking` (`Supervisor`).
   - **Claim Supervisor Graph (`agents/langgraph_workflow.py`):** Conditional `StateGraph` routing claim opening (`InvestigationAgent`) and answer evaluation (`VerificationAgent` → `CriticAgent` → `supervisor_route`), strictly enforcing human-only ownership approval (`awaiting_admin_review` or `escalated`).

3. **Backend & Infrastructure (`backend/app/`, `alembic/`, `deploy/`):**
   - **FastAPI API (`routers/`):** Auth (`register`, `login`, `me`), User Profile (`GET/PATCH /api/profile`, password change), Reports (`POST/GET/PATCH`, `media` upload/delete, `private-evidence` CRUD with 5-question cap, `matches/run`), Matches & Media, Claims & Verification (`answers` supporting 0-question claims, finder sanitised view), Recovery confirmation (one-time HMAC recovery codes), Notifications, System Health/Model Status, and Admin Console (report review/status, claim adjudication, user management, audit/agent logs, model training/checkpoints, evaluation).
   - **Database & Migrations:** 16 SQLAlchemy ORM tables with explicit `relationship()` definitions and composite indexes (`ix_reports_type_status`, `ix_matches_lost_score`, `ix_notifications_user_read`), managed via Alembic (`alembic/versions/dba0175de6b3_initial_schema.py`).
   - **Redis & Storage:** Atomic Redis ZSET sliding-window `RateLimiter` and `SharedCache` (with automatic in-memory fallback when `REDIS_URL` is unset), plus `StorageBackend` supporting local disk and Google Cloud Storage (`GCSStorageBackend` with metadata, retrieval, and deletion).

4. **Frontend Application (`frontend/src/`):**
   - Redesigned light editorial SaaS interface (`Inter` + `JetBrains Mono`, `#FAFAFA` canvas, `#FFFFFF` surfaces, `1px` hairline borders, `tabular-nums`, accessible focus states, responsive mobile drawer) covering all 19 routes across Landing, Auth, Overview, Report Lost/Found, My Reports, Item Details, Browse, Side-by-Side Photo Matching & Match Details, Claims, Verification, Recovery Tracking, Notifications, Profile, Settings, Review Center, Items & Model Admin, Agent Log, and Evaluation.

---

## 2. Completed Features Summary

- [x] Full codebase audit (`PROJECT_AUDIT.md`) & functionality gate (`FUNCTIONALITY_COMPLETION_REPORT.md`)
- [x] Real pretrained OpenCLIP (`ViT-B-32`) visual & cross-modal encoder
- [x] Real pretrained Sentence-Transformers (`all-MiniLM-L6-v2`) semantic text encoder with DB embedding caching
- [x] Trained PyTorch `MultimodalFusionNet` checkpoint (`data/checkpoints/fusion_latest.pt`)
- [x] Trained PyTorch `LostFoundGNN` checkpoint (`data/checkpoints/gnn_latest.pt`)
- [x] Honest evaluation metrics & checkpoint manager with explicit provenance disclaimers
- [x] Compiled LangGraph `StateGraph` supervisor workflows integrated into live backend matching & claims
- [x] Profile management, item editing/status management, multi-photo upload/delete, and `ItemFeature` persistence
- [x] Fixed 0-question claim verification deadlock and enabled sanitised finder recovery access
- [x] Alembic initial migration (`upgrade head` / `downgrade base` / PostgreSQL DDL verified)
- [x] Redis ZSET rate limiter & shared cache + GCS storage backend (verified via fake clients; in-memory/local active locally)
- [x] Multi-stage `Dockerfile`, `docker-compose.yml` (Postgres + Redis + API + healthchecks + volumes), and Cloud Run config (`deploy/cloudrun-service.yaml`, `docs/DEPLOY_CLOUD_RUN.md`)
- [x] Complete SaaS UI/UX redesign across all pages with side-by-side photo comparison matching UI

---

## 3. Deep Learning Models & Provenance

| Component | Implementation | Model / Checkpoint | Provenance / Notes |
|---|---|---|---|
| Visual Encoder | `intelligence/visual.py` (`ClipVisualEncoder`) | `open_clip:ViT-B-32:laion2b_s34b_b79k` | Pretrained weights; not claimed custom-trained |
| Text Encoder | `intelligence/text.py` (`SentenceTransformerTextEncoder`) | `sentence-transformers:all-MiniLM-L6-v2` | Pretrained 384-dim semantic encoder; not claimed custom-trained |
| Multimodal Fusion | `intelligence/scoring.py` (`MultimodalFusionNet`) | `data/checkpoints/fusion_latest.pt` | Custom PyTorch MLP trained on reproducible `synthetic_benchmark` |
| Graph Neural Net | `intelligence/gnn.py` (`LostFoundGNN`) | `data/checkpoints/gnn_latest.pt` | Custom 2-layer PyTorch GraphSAGE-style GNN trained on synthetic graph topology |

---

## 4. Key Dependencies & Licenses

- **Backend & ML (`backend/requirements.txt`, `backend/requirements-ml.txt`):** FastAPI (MIT), Uvicorn (BSD-3-Clause), SQLAlchemy (MIT), Alembic (MIT), Pydantic / pydantic-settings (MIT), bcrypt (Apache-2.0), PyJWT (MIT), Pillow (HPND), psycopg (LGPL-3.0), redis (MIT), google-cloud-storage (Apache-2.0), langgraph (MIT), scikit-learn (BSD-3-Clause), PyTorch / torchvision (BSD-3-Clause), open_clip_torch (MIT), sentence-transformers (Apache-2.0), pytest (MIT), httpx (BSD-3-Clause).
- **Frontend (`frontend/package.json`):** React / React DOM (MIT), react-router-dom (MIT), axios (MIT), lucide-react (ISC), Tailwind CSS (MIT), Vite (MIT), TypeScript (Apache-2.0), Vitest (MIT), @testing-library/react (MIT), jsdom (MIT).

---

## 5. Database Design

16 tables defined in `backend/app/models.py` with ORM relationships and indexes:
`users`, `locations`, `events`, `reports` (`ix_reports_type_status`, `text_embedding_json`), `item_features`, `media_files` (`storage_backend`, `object_key`, `signature_json`), `private_evidence`, `graph_edges` (`ix_graph_edges_src_rel`), `matches` (`ix_matches_lost_score`), `claims`, `investigations`, `verification_checks`, `agent_events`, `recovery_codes`, `notifications` (`ix_notifications_user_read`), `audit_logs`.

---

## 6. Test Results (Executed After Final Edits)

- **Backend, DL, LangGraph & Infra (`pytest -v` in `ANVIS-AI`):** **38 passed, 0 failed** (`tests/test_api.py`, `tests/test_dl_and_langgraph.py`, `tests/test_infra_and_features.py`, `tests/test_intelligence.py`).
- **Frontend Unit & Interaction Tests (`npm --prefix ANVIS-AI\frontend test`):** **6 passed, 0 failed** (`src/__tests__/app.test.tsx` via Vitest + React Testing Library).
- **Frontend Typecheck & Production Build (`npm --prefix ANVIS-AI\frontend run build`):** `tsc -b && vite build` passed with **0 errors**.
- **Live Full-Stack Verification (`http://localhost:5173` & `http://127.0.0.1:8000`):** Verified `GET /`, `GET /api/health`, `GET /api/system/model-status`, user authentication, and live LangGraph + OpenCLIP + Sentence-Transformers + Fusion + GNN matching.

---

## 7. Deployment Instructions

### Local Development
```powershell
cd c:\Users\haris\Downloads\ANVIS-AI\ANVIS-AI
..\.venv\Scripts\alembic.exe upgrade head
..\.venv\Scripts\python.exe -m backend.app.seed
..\.venv\Scripts\uvicorn.exe backend.app.main:app --port 8000
# In a second terminal:
cd frontend
npm run dev
```
Open `http://localhost:5173`. Demo accounts (`Password: DemoPassword!2026`): `owner@demo.anvis`, `finder@demo.anvis`, `admin@demo.anvis`.

### Docker Compose & Cloud Run
- **Docker Compose:** `docker compose up --build` starts PostgreSQL (`db`), Redis (`redis`), and the API+SPA (`api` on port `8000`).
- **Google Cloud Run:** See [docs/DEPLOY_CLOUD_RUN.md](docs/DEPLOY_CLOUD_RUN.md) and [deploy/cloudrun-service.yaml](deploy/cloudrun-service.yaml).

---

## 8. Known Limitations & Future Improvements

- **External Daemons / Cloud Services Not Installed Locally:** `docker`, `psql`, `redis-server`, and `gcloud` are not installed on this Windows host, and Chrome remote debugging (`DevToolsActivePort`) was unavailable for the automated Chrome MCP browser subagent. Live Postgres/Redis/GCS/Docker/Cloud Run execution should be verified in an environment with Docker Desktop and GCP credentials.
- **Model Training Data:** The shipped `fusion_latest.pt` and `gnn_latest.pt` checkpoints are trained on reproducible synthetic benchmarks (`provenance: "synthetic_benchmark"`). Once real verified claim outcomes accumulate in production, retrain from historical approved/rejected claim pairs for domain calibration.
- **Future Improvements:** Add `pgvector` HNSW indexing for large-scale candidate pre-filtering, outbound email/SMS notification adapters, and Playwright browser tests in CI.
