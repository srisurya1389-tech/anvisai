# Testing

## Run

From the repository root (with the virtual environment active):

```powershell
python -m pytest            # backend unit and API integration tests
cd frontend
npm run build               # TypeScript check plus production build
cd ..
```

Tests use a temporary SQLite database and a temporary upload folder. They do not touch `data/`.

## What is covered

| Area | File | Examples |
|---|---|---|
| Weights and baseline | `tests/test_intelligence.py` | normalisation, invalid weights rejected, weighted sum |
| Category, location, time | `tests/test_intelligence.py` | family matching, found-before-loss contradiction |
| Text and attributes | `tests/test_intelligence.py` | synonyms, colour/brand/digit contradictions |
| Visual fallback | `tests/test_intelligence.py` | similar images score higher than dissimilar ones |
| Pair scoring | `tests/test_intelligence.py` | source labels, visual source, contradiction penalty, disclaimer |
| Private evidence | `tests/test_intelligence.py` | question leakage rejected, salted digests, no plaintext |
| Triage and critic | `tests/test_intelligence.py` | bounded triage, self-claim escalation, no approval output |
| Authentication | `tests/test_api.py` | register, login, wrong password, bad token, admin role not self-assignable |
| Authorization | `tests/test_api.py` | role checks on reporting, admin routes, object visibility, notifications scope |
| Upload validation | `tests/test_api.py` | text file rejected (415), fake PNG rejected (400) |
| Moderation | `tests/test_api.py` | pending reports invisible until approved |
| Privacy | `tests/test_api.py` | private evidence hidden from owner and from detail views |
| Verification workflow | `tests/test_api.py` | match, claim, answers, staff gate, sanitised timeline, approval, code, one-time use |
| Recovery expiry | `tests/test_api.py` | expired code refused |

## Not yet covered

- PostgreSQL behaviour (tests run on SQLite).
- Real visual model path (`ClipVisualEncoder`), which needs torch and weights.
- Load and concurrency tests.
- Browser end-to-end tests (Playwright). The frontend is verified by type checking and a production build.

## Frontend checks

`npm run build` runs `tsc -b` and `vite build`. A clean build is required before packaging.
