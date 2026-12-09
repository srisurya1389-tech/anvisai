# ANVIS AI — Production Readiness Assessment

**Assessment Date:** 2026-12-09  
**Strict Classification Legend:** **PASS** (verified live/test), **PARTIAL** (code implemented & verified via mocks/simulation; live cloud/container pending), **FAIL** (blocking flaw remaining), **NOT TESTED** (external runtime/binary unavailable locally).

---

## 1. Infrastructure & Deployment Matrix

| Component | Status | Verification Evidence | Notes & Action Required |
| :--- | :--- | :--- | :--- |
| **Dockerfile & Startup Command** | **PARTIAL** | Inspected `Dockerfile`: multi-stage Node 22 SPA build + Python 3.12 non-root (`uid 10001`), runs `alembic upgrade head && uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers --forwarded-allow-ips '*'`. Built frontend served cleanly via `FRONTEND_DIST` on `http://127.0.0.1:8012/api/health`. | Docker image build itself is **NOT TESTED** (`docker` CLI is not installed on this Windows workstation). |
| **PostgreSQL 16 + Alembic Migrations** | **PARTIAL** | Alembic `upgrade head -> downgrade base -> upgrade head` verified via `test_alembic_upgrade_downgrade_and_security_headers`; `_normalise_db_url()` converts `postgres://` and `postgresql://` → `postgresql+psycopg://` (`test_security_hardening_uploads_traversal_jwt_and_search_escaping`). | Live PostgreSQL 16 engine connectivity & Compose startup are **NOT TESTED** (`postgres` / `docker` absent locally). |
| **Redis 7 Rate Limiting & Shared Cache** | **PARTIAL** | `RateLimiter` sliding-window ZSET Lua/pipeline logic & `SharedCache` TTL/delete verified cleanly in `test_redis_rate_limiter_and_shared_cache_with_fake_redis` using `FakeRedis`. Graceful fallback to in-memory limiter/cache verified live (`/api/health`). | Live Redis 7 server connectivity is **NOT TESTED** (`redis-server` / `docker` absent locally). |
| **Google Cloud Storage (GCS Private Media)** | **PARTIAL** | `GCSStorageBackend` save/read/metadata/delete + `Cache-Control: private, max-age=300` verified against `FakeGCSClient`; `get_storage_backend()` now fails closed (`RuntimeError`) in `APP_ENV=production` if GCS fails (`test_production_startup_validation_rejects_unsafe_config`). | Live GCP Cloud Storage bucket upload/download is **NOT TESTED** (GCP credentials unavailable locally). |
| **Google Cloud Run Deployment (`deploy/cloudrun-service.yaml`)** | **NOT TESTED** | Manifest & `docs/DEPLOY_CLOUD_RUN.md` aligned (`4Gi` RAM, `2` vCPU, `startupProbe`/`livenessProbe` on `/api/health`, Secret Manager refs for `SECRET_KEY`, `DATABASE_URL`, `REDIS_URL`). | Live `gcloud run deploy` is **NOT TESTED** (`gcloud` CLI absent / no paid deployment performed). |
| **Vercel Multi-Service Config (`vercel.json`)** | **PARTIAL** | `vercel.json` valid JSON (`backend` FastAPI + `frontend` Vite); earlier `VERCEL=1` simulation verified cold-start DB init and routes cleanly. | Live Vercel deploy after final commit `5b870b6` / `react-router-dom@7.18.7` upgrade is **NOT TESTED**. |

---

## 2. Production Security & Configuration Readiness

| Control | Status | Evidence |
| :--- | :--- | :--- |
| **Production Secret & Env Startup Validation** | **PASS** | `validate_startup_config()` (`config.py`) rejects missing, `<32` char, or placeholder (`dev-only-insecure`, `replace-with-`, `change-me`) `SECRET_KEY` when `APP_ENV=production` (non-Vercel), rejects `*` CORS origins, requires non-empty `GCS_BUCKET`, and validates `ADMIN_PASSWORD`. Verified by `test_production_startup_validation_rejects_unsafe_config`. |
| **Production Frontend Dependencies (`npm audit --omit=dev`)** | **PASS** | Upgraded `react-router-dom` from `6.27.0` to **`7.18.7`**. `npm --prefix ANVIS-AI\frontend audit --omit=dev` exited `0` (`found 0 vulnerabilities`). |
| **Frontend Bundle Credential Exposure Scan** | **PASS** | `Select-String` scan across `frontend/dist/assets/*.js` for secret/key/credential tokens returned 0 matches; `.env` is excluded by `.gitignore`, `.dockerignore`, and `ANVIS-AI-FINAL.zip`. |
| **EXIF / GPS Photo Metadata Stripping** | **PASS** | `read_upload()` (`services/media.py`) transposes orientation (`ImageOps.exif_transpose`) and strips EXIF/GPS tags before saving (`test_exif_gps_metadata_stripped_on_upload`). |
| **Dev Tooling Advisories (`npm audit`)** | **PARTIAL** | 6 dev-only advisories remain strictly inside build/test packages (`vite <=6.4.3`, `esbuild <=0.24.2`, `vitest <=4.1.10`, `tinypool <=2.1.1`); requires breaking major upgrades (`vite@8`, `vitest@5`), not bundled in `dist/`. |

---

## 3. Go / No-Go Summary Before Public Launch

1. **Local Hackathon Demo Readiness:** **READY** — All 48 backend/AI/E2E tests, 12 frontend/axe tests, TypeScript check, Vite production bundle, and headless Chrome Lighthouse audits (`100` accessibility / `100` best practices) pass cleanly.
2. **Public Cloud Run Production Launch:** **CONDITIONAL** on executing `docker compose up --build` / `gcloud run deploy` in an environment with Docker + Cloud SQL + Memorystore + GCS + Secret Manager credentials (`SECRET_KEY` >= 32 chars, `APP_ENV=production`, `DEMO_MODE=false`, `STORAGE_BACKEND=gcs`).
