# ANVIS AI — Performance & Efficiency Report

**Project:** ANVIS AI — Autonomous Multimodal Lost & Found Investigation Network  

---

## 1. Key Performance Optimizations Implemented

1. **Eliminated N+1 Queries on Report, Match, and Claim Listings (`backend/app/serializers.py`):**
   - Added batch-prefetched `reports_out(db, reports, viewer)`, `matches_out(db, matches)`, and `claims_out(db, claims, viewer)` helpers plus bulk `db.add_all()` trace insertion in `backend/app/services/audit.py`.
2. **Eliminated Full-Table Graph Scan & Loop Flushing (`backend/app/services/matching.py`):**
   - Replaced `select(GraphEdge)` (unbounded full-table scan) with a scoped **2-hop ego-graph query** around the lost report, candidate found reports, and their shared locations/events.
   - Batch-loaded `MediaFile` signatures, `Location` records, existing `Match` rows, and `candidate_for` edges once per run instead of per-candidate DB queries.
   - Consolidated per-match `db.flush()` calls inside the result persistence loop into a **single `db.flush()`** before recording traces.
3. **Offline-First Model Cache Resolution (`backend/intelligence/text.py`):**
   - `SentenceTransformerTextEncoder` now loads with `local_files_only=True` first and falls back to online HuggingFace fetch only if local weights are missing, eliminating multi-retry HTTP stalls in offline/container/sandbox environments.
4. **Persisted Embedding Reuse (`backend/app/services/matching.py`):**
   - Text embeddings (`text_embedding_json` on `Report`) and visual signatures (`signature_json` on `MediaFile`) are persisted once and reused on subsequent matching runs without re-running transformer/visual encoders.
5. **Frontend Bundle Code Splitting & Render Efficiency:**
   - Applied `React.lazy` + `Suspense` across 13 secondary and admin routes in `frontend/src/App.tsx`, splitting the Three.js scene and feature pages into on-demand chunks.
   - Added 200ms input debouncing + `AbortController` request cancellation in `frontend/src/pages/Browse.tsx`.
   - Updated `NetworkScene3D.tsx` to pause the `requestAnimationFrame` loop via `IntersectionObserver` when off-screen or when `document.visibilityState === "hidden"`, and to render a static frame when `prefers-reduced-motion: reduce` is enabled.

---

## 2. Measured Backend Benchmarks (Observed)

*Measured against in-memory SQLite with SQLAlchemy `before_cursor_execute` instrumentation on 1 lost report + 25 found reports (`SentenceTransformer` enabled via cached `all-MiniLM-L6-v2` model):*

| Benchmark | Before Optimization | After Optimization | Observed Impact |
| :--- | :--- | :--- | :--- |
| **`SentenceTransformer` offline startup + first `run_matching(25)`** | `96,447.25 ms` (96.4s due to HuggingFace Hub retry backoffs) | **`612.52 ms`** (after `local_files_only=True` check) | **~157x faster** offline cold inference |
| **`run_matching(25)` with cached DB embeddings** | N/A (not isolated prior) | **`101.59 ms`**, `164` SQL queries (down from `214` first-pass queries) | **~6x faster** than first pass; avoids re-encoding 26 reports |
| **`reports_out(25 found reports)` serialization** | ~100–125 queries (`report_out` N+1 loop; estimated from 4–5 queries/item) | **`4` SQL queries**, **`9.07 ms`** | Constant query count independent of page size |

---

## 3. Measured Frontend Bundle Sizes (Observed from `vite build`)

| Chunk | Size Before Route Splitting | Size After Route Splitting (`vite build`) |
| :--- | :--- | :--- |
| **Initial entry JS (`index-*.js`)** | `335.82 kB` (`100.39 kB` gzip) | **`276.67 kB`** (`88.99 kB` gzip) — **-17.6% raw (-11.4% gzip)** |
| **Three.js vendor chunk (`three-*.js`)** | `525.20 kB` (`130.89 kB` gzip) — lazy-loaded only on Landing & Evaluation | `525.20 kB` (`130.89 kB` gzip) — still lazy-loaded |
| **Split page chunks (14 lazy routes)** | Bundled eagerly into `index` | `1.25 kB` – `10.82 kB` per route (`ReportDetail`, `ClaimDetail`, `MatchResults`, `Admin`, `AdminItems`, etc.) |
| **CSS (`index-*.css`)** | `31.34 kB` (`5.82 kB` gzip) | `32.29 kB` (`6.02 kB` gzip) |

---

## 4. Remaining Optimization Opportunities

- **`AgentEvent` Batch Primaries in `record_traces()`:** `record_traces()` now uses `db.add_all()` instead of loop `db.add()` calls, though SQLite still issues per-row `INSERT ... RETURNING id` statements when populating primary keys (~100ms total on 25 candidates).
- **Large Dataset Vector Indexing:** Current candidate retrieval compares a lost report against all `open` found reports (`reporter_id != lost.reporter_id`); for >10,000 open items, adding pgvector ANN indexing or category/date pre-filtering is recommended.
