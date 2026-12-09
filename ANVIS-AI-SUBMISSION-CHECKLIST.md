# ANVIS AI — Hackathon Submission Checklist

**Project:** ANVIS AI — Autonomous Multimodal Lost & Found Investigation Network  
**Repository Root:** `c:\Users\haris\Downloads\ANVIS-AI\ANVIS-AI`  
**Final Clean Archive:** `c:\Users\haris\Downloads\ANVIS-AI\ANVIS-AI-FINAL.zip`

---

## Pre-Submission Verification Checklist

- [x] **End-to-End Application Flow Verified (`48 passed` pytest, `12 passed` Vitest):**
  - Registration → Login → Lost Report → Found Report → Admin Moderation → AI Matching → Active Evidence Discovery → Ownership Verification → Admin Human Approval → One-Time Recovery Confirmation.
- [x] **AI Integrity & Honesty Preserved:**
  - Real `OpenCLIP` (`ViT-B-32`), `SentenceTransformer` (`all-MiniLM-L6-v2`), PyTorch `MultimodalFusionNet`, PyTorch `LostFoundGNN`, and LangGraph `StateGraph` supervisor verified in `test_dl_and_langgraph.py`.
  - Explicit `"mode": "fallback"` and `"provenance": "synthetic_benchmark"` labelling confirmed; AI never independently approves ownership.
- [x] **Security Hardening Verified:**
  - `react-router-dom@^7.18.7` upgrade complete (`npm audit --omit=dev`: `0 vulnerabilities`).
  - `validate_startup_config()` rejects weak `SECRET_KEY`, `*` CORS, missing `GCS_BUCKET`, and placeholder `ADMIN_PASSWORD` in production (`test_production_startup_validation_rejects_unsafe_config`).
  - EXIF/GPS metadata stripped on upload (`test_exif_gps_metadata_stripped_on_upload`).
  - Private evidence hashed per token via salted HMAC-SHA256; never exposed to claimants.
  - Zero credentials/secrets detected in `frontend/dist/` or tracked Git files.
- [x] **Accessibility Verified:**
  - Headless Chrome Lighthouse on `/`, `/login`, `/register`: **100 Accessibility / 100 Best Practices**.
  - Automated `axe-core` suite (`a11y.test.tsx`): **0 violations** across `Landing`, `Login`, `Register`, `Layout`, `Browse`, and `ReportForm` (fixed missing accessible profile link name in `Layout.tsx` and `<main>`/`<footer>` landmarks in `Auth.tsx`).
- [x] **All Required Report Deliverables Present:**
  - `ANVIS-AI-CODEBASE-AUDIT.md`
  - `ANVIS-AI-SECURITY-AUDIT.md`
  - `ANVIS-AI-TEST-REPORT.md`
  - `ANVIS-AI-PERFORMANCE-REPORT.md`
  - `ANVIS-AI-FINAL-QUALITY-REPORT.md`
  - `ANVIS-AI-PRODUCTION-READINESS.md`
  - `ANVIS-AI-FINAL-TEST-RESULTS.md`
  - `ANVIS-AI-SUBMISSION-CHECKLIST.md`
- [x] **Clean Archive Packaged (`ANVIS-AI-FINAL.zip`):**
  - Excludes `.env`, `.git`, `node_modules`, `.venv`, `__pycache__`, `.pytest_cache`, `dist/`, `data/`, and temporary logs/caches.
- [ ] **Manual / External Cloud Steps Required on Target Host (NOT TESTED Locally):**
  - [ ] Run `docker compose up --build` against live Docker Desktop (verify live PostgreSQL 16 + Redis 7).
  - [ ] Deploy to Google Cloud Run (`gcloud run deploy` via `docs/DEPLOY_CLOUD_RUN.md`) with Cloud SQL, Memorystore, Secret Manager, and GCS bucket permissions.
  - [ ] Run `git push origin main` after final commit if syncing the final submission commit to GitHub.
