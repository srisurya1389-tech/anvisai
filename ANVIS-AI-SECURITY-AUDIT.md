# ANVIS AI — Security Audit

**Project:** ANVIS AI — Autonomous Multimodal Lost & Found Investigation Network  
**Scope:** Authentication, RBAC, secrets, JWT handling, uploads, privacy isolation, rate limiting, and dependencies  

---

## 1. Security Strengths & Controls Verified

1. **Private Evidence Isolation:**
   - Finder-authored verification answers are never stored in plaintext. Each token is stored as a salted HMAC-SHA256 digest in `private_evidence` (`backend/intelligence/evidence.py`, `backend/app/services/evidence.py`).
   - `question_is_safe()` blocks questions that leak answer words back to claimants (`422` on creation).
   - Claimants receive only question prompts and boolean `answered` status (`backend/app/serializers.py`); pass/fail verdicts and token F1 scores remain `admin`-only.
2. **Role-Based Access Control (RBAC):**
   - `require_roles` in `backend/app/deps.py` reads `user.role` and `user.is_active` from the database on every request rather than trusting JWT claims blindly.
   - Public registration (`RegisterIn` in `schemas.py`) restricts roles strictly to `"owner"` or `"finder"` (`422` if `"admin"` is supplied).
   - Lost item reports, matches, match details, and lost-item media are accessible only to the owning user or an administrator (`authz.py`, `routers/matches.py`).
   - AI agents (`CriticAgent`, `VerificationAgent`, `Supervisor`) never emit `"approved"` decisions; only `admin` users can approve or reject claims (`routers/admin.py`, `services/claims.py`).
3. **One-Time Recovery Codes:**
   - 48-bit random recovery codes (`generate_recovery_code()`) are hashed with HMAC-SHA256 (`fingerprint_code()`), shown once upon approval, scoped to an expiry TTL, locked after 5 failed verification attempts (`recovery.py`), and verified via `hmac.compare_digest`.
4. **Password Hashing:**
   - Uses `bcrypt` with cost factor 12 (`hash_password()` / `verify_password()` in `security.py`).
5. **SQL Injection & File Path Isolation:**
   - All ORM queries use parameterized SQLAlchemy expressions; user-uploaded filenames are discarded in favor of UUID-generated storage keys (`services/media.py`).

---

## 2. Security Vulnerabilities & Weaknesses Fixed

| Severity | Finding | Fix Applied | File(s) |
| :--- | :--- | :--- | :--- |
| **High** | **Rate-limit bypass via spoofed `X-Forwarded-For` header:** `client_ip()` trusted the leftmost comma-separated `X-Forwarded-For` value supplied by the client. | Rewrote `client_ip()` to prefer `X-Vercel-Forwarded-For` / `X-Real-IP` / direct loopback host or the rightmost proxy hop, plus added per-account login throttling (`login-acct:<email>`), per-user recovery (`recovery:<uid>`), report (`report:<uid>`), and matching (`match:<uid>`) rate limits. | `backend/app/ratelimit.py`, `routers/auth.py`, `routers/recovery.py`, `routers/reports.py` |
| **Medium** | **CORS wildcard methods/headers with `allow_credentials=True`:** `allow_methods=["*"]`, `allow_headers=["*"]`. | Restricted `CORSMiddleware` to explicit methods (`GET`, `POST`, `PATCH`, `DELETE`, `OPTIONS`) and headers (`Authorization`, `Content-Type`, `Accept`). | `backend/app/main.py` |
| **Medium** | **Missing decompression-bomb, image dimension, and EXIF metadata stripping:** `read_upload()` called `Image.verify()` without bounding pixel dimensions or stripping camera EXIF/GPS metadata. | Set `Image.MAX_IMAGE_PIXELS = 16_000_000`, enforced `8px <= w, h <= 6000px`, verified `img.format`, transposed orientation (`ImageOps.exif_transpose`), stripped EXIF/GPS tags via clean Pillow re-encoding (`test_exif_gps_metadata_stripped_on_upload`), and rolled back uploaded objects if transaction commit fails. | `backend/app/services/media.py`, `backend/app/routers/reports.py` |
| **Medium** | **Path normalization check in `LocalStorageBackend`:** Replacing `".."` alone was weaker than canonical containment verification. | Added explicit `.resolve()` root-directory containment checks raising `ValueError` on traversal keys (verified by `test_security_hardening_uploads_traversal_jwt_and_search_escaping`). | `backend/app/services/storage.py` |
| **Medium** | **Open-redirect defense & React Router `6.x` advisories:** `Login` navigated directly to `location.state.from` and `react-router-dom@6.27.0` carried upstream `6.x` advisories. | Constrained `from` in `Auth.tsx` to relative single-slash paths (`!startsWith("//") && !includes("\\")`) AND upgraded cleanly to **`react-router-dom@7.18.7`** (`npm audit --omit=dev` now reports **0 vulnerabilities**). | `frontend/src/pages/Auth.tsx`, `frontend/package.json` |
| **Low-Med** | **JWT missing `type` claim & required claims enforcement:** Refresh/other token confusion could occur if future token types are added. | Added `"type": "access"` and `"jti"` to `create_access_token()`, and enforced `options={"require": ["sub", "exp", "iat"]}` plus `type` check in `decode_access_token()`. | `backend/app/security.py` |
| **Low-Med** | **Missing HTTP security headers on sensitive endpoints:** Responses lacked `Permissions-Policy`, `Cross-Origin-Opener-Policy`, and `Cache-Control: no-store`. | Added `Permissions-Policy`, `Cross-Origin-Opener-Policy: same-origin`, and `Cache-Control: no-store` on auth, admin, claims, recoveries, and profile routes. | `backend/app/main.py` |
| **Low** | **Whitespace-only fields & weak repetitive passwords accepted; SQL LIKE wildcards unescaped; invalid `check_id` accepted in answers payload.** | Added `.strip()` length validators and multi-class password checks (`schemas.py`), LIKE wildcard escaping (`reports.py`, `admin.py`), strict `check_id` set check (`claims.py`), and critical warning when `SECRET_KEY` is unset/default on Vercel (`config.py`). | `schemas.py`, `reports.py`, `admin.py`, `claims.py`, `config.py` |

---

## 3. Static & Dependency Security Audit Results

- **Python AST Scan (executed on `backend/**/*.py`):** `0` findings for `eval`, `exec`, `pickle.load`/`loads`, `yaml.load`, or unsafe `torch.load` without `weights_only=True`. (`pip check`: `No broken requirements found`.)
- **NPM Production Dependency Audit (`npm --prefix ANVIS-AI\frontend audit --omit=dev`):** **`found 0 vulnerabilities`** after upgrading to `react-router-dom@^7.18.7` and removing unpinned `6.x` risk.
- **NPM Full Dev Audit (`npm audit`):** Reported **6 advisories** strictly inside dev/test tooling (`esbuild <=0.24.2`, `vite <=6.4.3`, `tinypool <=2.1.1`, `vitest <=4.1.10`) requiring major version bumps (`vite@8.x`, `vitest@5.x`); not shipped in production static build assets (`dist/`).
- **Frontend Bundle Secret Scan:** Regex scan over `frontend/dist/assets/*.js` for `SECRET_KEY`, `DATABASE_URL`, `ADMIN_PASSWORD`, `GCS_BUCKET`, and key markers returned **0 matches**.

---

## 4. Remaining Security Gaps / Operational Requirements

- **Vercel Deployment `SECRET_KEY`:** Non-Vercel `APP_ENV=production` deployments (Docker, Cloud Run, servers) fail startup immediately via `validate_startup_config()` (`config.py`) if `SECRET_KEY` is missing/weak/placeholder, `CORS_ORIGINS` contains `*`, `GCS_BUCKET` is missing when `STORAGE_BACKEND=gcs`, or `ADMIN_PASSWORD` is weak/placeholder (`test_production_startup_validation_rejects_unsafe_config`). When `_ON_VERCEL` is set, missing/weak `SECRET_KEY` logs a warning so preview deploys without env vars still boot; **set `SECRET_KEY` (32+ chars), `DATABASE_URL`, and `STORAGE_BACKEND=gcs` before production launch**.
- **Production GCS Fail-Closed:** `get_storage_backend()` (`storage.py`) now raises `RuntimeError` if `APP_ENV=production` and GCS initialization fails, preventing silent fallback to ephemeral container disk, and sets `Cache-Control: private, max-age=300` on uploaded GCS blobs.
- **Local `.venv` Extra Packages:** The local developer `.venv` contains legacy transitive tools (`python-jose`, `passlib`, `ecdsa`, `rsa`) from earlier prototypes; they are NOT listed in `backend/requirements.txt` and are not packaged in Docker or Vercel.
