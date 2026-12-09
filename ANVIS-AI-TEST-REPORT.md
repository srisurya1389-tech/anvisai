# ANVIS AI — Test Execution Report

**Project:** ANVIS AI — Autonomous Multimodal Lost & Found Investigation Network  
**Scope:** Executed automated verification across backend, deep learning, LangGraph agents, Active Evidence Discovery, security hardening, and frontend React UI after final edits.

---

## 1. Test Suites Executed & Observed Outcomes

### A. Backend & AI Pytest Suite (`..\.venv\Scripts\python.exe -m pytest -v`)
- **Result:** **48 passed, 0 failed** in `81.42s` (1 PyTorch `FutureWarning` on `torch.jit.load` fallback in Python 3.14).
- **Test Modules:**
  - `tests/test_api.py` (**12 passed**): Auth registration/login/duplicate `409`, admin-role rejection (`422`), role-based report submission (`403`), upload MIME/image validation (`415`, `400`), pending-review moderation gate, private lost report isolation (`404`), private evidence HMAC isolation & safety rejection (`422`), full claim/verification/recovery workflow, expired recovery code refusal, RBAC boundaries (`403`/`404`), user-scoped notifications.
  - `tests/test_dl_and_langgraph.py` (**6 passed**): Real `SentenceTransformer` (`all-MiniLM-L6-v2`) semantic similarity ranking, real `OpenCLIP` (`ViT-B-32`) 512-d embeddings & cross-modal text-image scoring, PyTorch `MultimodalFusionNet` training/checkpointing/ROC-AUC validation, PyTorch `LostFoundGNN` training/checkpointing/`GraphAgent` link scoring, `MatchingSupervisorGraph` end-to-end LangGraph execution, ranking metrics (`roc_auc`, `mrr`, `recall@1`, `recall@5`).
  - `tests/test_hackathon_scenarios.py` (**10 passed**): Distractor separation with contradicting brands/serial digits, concurrent double-claim blocking (`409`) & sequential competing claim flagging (`competing_claims_on_item`), Active Evidence Discovery gap analysis & diagnostic question ranking (`discover_evidence`, `InvestigationAgent`), graceful fallback on failing/missing AI models & corrupt `.pt` checkpoints, security hardening (path traversal `ValueError`, tiny image `422`, blank fields `422`, wrong JWT `type` `401`, Postgres URL normalization, SQL LIKE `%` wildcard escaping, `X-Forwarded-For` proxy-hop handling), recovery code 5-attempt lockout + `403` claimant refusal, EXIF GPS metadata stripping (`test_exif_gps_metadata_stripped_on_upload`), batch `claims_out`/`matches_out` parity (`test_batch_claim_match_serializers_and_evaluation_e2e`), production config validation & fail-closed GCS enforcement (`test_production_startup_validation_rejects_unsafe_config`), and full E2E lifecycle + audit/agent trace verification (`test_ai_audit_trail_and_e2e_evidence_integrity`).
  - `tests/test_infra_and_features.py` (**7 passed**): Profile update & password rotation, report edits / multi-photo upload & delete / 5-question cap, 0-question claim path & finder handover confirmation, admin queues & synthetic training triggers, Redis `RateLimiter` / `SharedCache` (with `FakeRedis`), `LocalStorageBackend` & `GCSStorageBackend` (with `FakeGCSClient`), Alembic upgrade/downgrade cycle on SQLite & security response headers.
  - `tests/test_intelligence.py` (**13 passed**): Weight normalization & invalid JSON/negative rejection, weighted sum bounds, category/location/time compatibility, synonym-based text similarity, attribute contradiction penalty, deterministic visual histogram similarity, safe question rules, salted HMAC token digest F1 scoring, bounded triage confidence, `CriticAgent` and `Supervisor` non-approval invariants.

### B. Frontend Verification (`npm --prefix ANVIS-AI\frontend`)
- **TypeScript Check (`npm run typecheck` / `tsc --noEmit`):** **0 errors** (exit code 0).
- **Frontend Unit & Accessibility Tests (`npm test` / `vitest run`):** **12 passed, 0 failed** across 2 test files (`frontend/src/__tests__/app.test.tsx` + `a11y.test.tsx`, 7.06s duration):
  - `app.test.tsx` (**8 passed**): Landing action links/disclaimer, 0-question Verify flow, ReportForm date validation, MatchResults breakdown/contradictions, Browse debounced AbortSignal filters, SignalMeter/LoadingState/AuthImage semantics, DemoBanner toggle, ClaimDetail Evidence Discovery prompts & Login `//evil.example` redirect guard.
  - `a11y.test.tsx` (**4 passed, 0 `axe-core` violations**): `Landing` landmarks/headings, `Login` & `Register` form/main landmarks, `Layout` skip link + `Escape` mobile drawer close + `Profile` link accessible name (`link-name` fixed), and `ReportForm` form-label rules.
- **Headless Chrome Lighthouse Audits (live built SPA served by FastAPI):**
  - `/`: `accessibility = 100`, `best-practices = 100` (only `valid-source-maps` < 1 in best-practices).
  - `/login`: `accessibility = 100`, `best-practices = 100` (`audits<1: []`).
  - `/register`: `accessibility = 100`, `best-practices = 100` (`audits<1: []`).
- **Production Bundle (`npm run build` / `tsc -b && vite build`):** **Passed** in `8.54s` (`dist/assets/index-B9EJK3-3.js` `293.49 kB` / `95.06 kB` gzip; `three` `525.20 kB` / `130.89 kB` gzip).

### C. Static, Structural & Dependency Checks
- `python -m compileall -q ANVIS-AI\backend ANVIS-AI\tests`: Passed (`0` syntax errors).
- `python -m pip check`: Passed (`No broken requirements found`).
- Python AST security pattern scan across `backend/**/*.py`: Passed (`0` unsafe calls).
- Built frontend secret grep across `frontend/dist/assets/*.js`: Passed (`0` secret matches).
- `vercel.json` & `frontend/vercel.json` JSON syntax checks: Passed.
- `npm --prefix ANVIS-AI\frontend audit --omit=dev`: **PASS (`found 0 vulnerabilities`)** after upgrading to `react-router-dom@^7.18.7`. (`npm audit` with devDependencies reports 6 advisories strictly inside `vite`/`esbuild`/`vitest`/`tinypool`).

---

## 2. Realistic Hackathon Scenario Coverage

| Scenario | Test Coverage Status | Verification Basis |
| :--- | :--- | :--- |
| 1. Correct lost-and-found matches | **Passed** | `test_full_verification_and_recovery_workflow`, `test_langgraph_matching_supervisor_connects_all_agents`, `test_dl_and_langgraph.py` |
| 2. Similar-looking but different objects | **Passed** | `test_similar_looking_but_different_objects_are_separated`, `test_pair_evaluation_is_transparent_and_penalised` |
| 3. Multiple ownership claims | **Passed** | `test_multiple_and_competing_ownership_claims` (`409` active lock + `competing_claims_on_item` flag) |
| 4. Incorrect verification answers | **Passed** | `test_full_verification_and_recovery_workflow`, `test_answer_scoring_uses_salted_digests` |
| 5. Missing evidence & diagnostic Q selection | **Passed** | `test_active_evidence_discovery_gaps_and_question_ranking`, `test_zero_question_claim_and_finder_recovery_flow` |
| 6. Unauthorized access | **Passed** | `test_owner_cannot_reach_admin_or_other_claims`, `test_lost_reports_are_private_to_owner_and_admin`, `test_security_hardening_uploads_traversal_jwt_and_search_escaping` |
| 7. Invalid image uploads | **Passed** | `test_upload_validation` (`415`, `400`), `test_security_hardening_uploads_traversal_jwt_and_search_escaping` (`422` tiny dimensions) |
| 8. Database persistence & escaping | **Passed** | `test_alembic_upgrade_downgrade_and_security_headers`, LIKE escaping check, benchmark script |
| 9. Failed AI services | **Passed** | `test_failed_ai_services_degrade_to_honest_fallbacks` |
| 10. Secure recovery confirmation | **Passed** | `test_recovery_code_locks_after_max_attempts_and_refuses_owner`, `test_expired_recovery_code_is_refused` |

---

## 3. Checks Explicitly Marked `NOT TESTED`

The following integrations were **NOT TESTED** live because external services, credentials, or binaries were unavailable on this workstation:
1. **Live PostgreSQL 16 execution & Alembic Postgres migrations:** `NOT TESTED` (tested on SQLite; `Fake` / string normalization tested for Postgres URLs).
2. **Live Redis instance:** `NOT TESTED` (verified using `FakeRedis` mock implementing `ZSET` sliding window and KV TTL).
3. **Live Google Cloud Storage bucket:** `NOT TESTED` (verified using `FakeGCSClient` mock).
4. **Docker container build & `docker compose up`:** `NOT TESTED` (`docker` CLI is not installed on this Windows host).
5. **Live Vercel cloud deployment after final commit:** `NOT TESTED` (`vercel` CLI is unauthenticated locally).
