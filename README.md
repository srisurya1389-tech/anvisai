# ANVIS AI — Autonomous Multimodal Lost & Found Investigation Network

**Find it. Investigate it. Verify it. Return it.**

ANVIS AI is a working foundation for a lost-and-found platform for colleges and public places. Owners
report lost items; finders report found items; a transparent matching pipeline ranks candidates; an
Active Evidence Discovery workflow asks ownership-verification questions; and staff decide and confirm
recovery with one-time codes.

> **What this is:** a runnable end-to-end system with real authentication, role enforcement, a database,
> an investigation workflow, audit logging, tests, and a React interface.
>
> **What this is not:** a trained AI system. No model weights are shipped. The matching baseline is
> transparent weighted logic. See [docs/FEATURE_STATUS.md](docs/FEATURE_STATUS.md) for the exact list.

---

## 1. Quick start on Windows (demo mode, no paid keys)

You need **Python 3.12 or 3.13**, **Node.js 20 or 22**, and **Git** (optional).
Open **PowerShell** in the `ANVIS-AI` folder.

### 1.1 Backend

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend\requirements.txt
copy .env.example .env
```

Open `.env` in Notepad and set `SECRET_KEY` to a long random value and `ADMIN_PASSWORD` to a password of
at least 10 characters. Then:

```powershell
python -m backend.app.seed
python -m uvicorn backend.app.main:app --reload --port 8000
```

Leave that window open. Check it works: open <http://localhost:8000/api/health> (should show `{"status":"ok"}`).
Interactive API docs: <http://localhost:8000/docs>.

### 1.2 Frontend (second PowerShell window, same folder)

```powershell
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. The Vite dev server proxies `/api` to the backend on port 8000.

### 1.3 Demo accounts

The seed script creates `owner@demo.anvis`, `finder@demo.anvis` and `admin@demo.anvis`. The password is
`DemoPassword!2026` unless you set `DEMO_PASSWORD` before running the seed. These accounts and all items
prefixed `[DEMO]` are **sample data for demonstration only**.

Try the flow:

1. Sign in as **owner** → *My reports* → *Find matches* on the lost wallet → *Submit claim*.
2. Sign in as **admin** → *Admin dashboard* → approve pending reports if any → open the claim → record a decision.
   Approving issues a one-time recovery code (shown once).
3. Sign in as **admin** (or the finder) → *Recovery tracking* → enter the code to confirm pickup.

### 1.4 Run with Docker (optional)

```powershell
copy .env.example .env
docker compose up --build
```

Then open <http://localhost:8000>. Docker Desktop must be running. The compose file starts PostgreSQL.

---

## 2. Repository layout

```
ANVIS-AI/
├── frontend/        React + TypeScript + Vite + Tailwind (14 product screens plus browse and notifications)
├── backend/         FastAPI, SQLAlchemy, JWT, RBAC, uploads, rate limiting, audit log, seed data
│   └── app/
├── intelligence/   Matching: text, attributes, features, visual encoders, scoring, fusion interface
├── agents/          Deterministic agents: Supervisor, Vision, Description, Matching, Location/Time,
│                    Graph, Investigation, Verification, Critic, Recovery
├── tests/           Unit and API integration tests
├── docs/            Architecture, API, threat model, testing, database, Cloud Run, feature status
├── Dockerfile       Multi-stage build (frontend build, then API serving the SPA)
├── docker-compose.yml
├── .env.example
└── pytest.ini
```

## 3. Running tests

```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest
cd frontend ; npm run build ; cd ..
```

Details and what is covered: [docs/TESTING.md](docs/TESTING.md).

## 4. Documentation

| Document | Purpose |
|---|---|
| [docs/FEATURE_STATUS.md](docs/FEATURE_STATUS.md) | What works, what is planned, what needs model weights or credentials |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Components, matching pipeline, agents, graph model, LangGraph integration point |
| [docs/API.md](docs/API.md) | Endpoints, roles, request and response shapes |
| [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) | Threats, mitigations, residual risks |
| [docs/TESTING.md](docs/TESTING.md) | Test suite and how to run it |
| [docs/DATABASE.md](docs/DATABASE.md) | Schema, initialisation, migration status |
| [docs/DEPLOY_CLOUD_RUN.md](docs/DEPLOY_CLOUD_RUN.md) | Google Cloud Run deployment |

## 5. Principles

- A similarity score is **never** proof of ownership. Staff verify every claim.
- No AI model approves ownership. Agents recommend; administrators decide.
- Finder-private evidence is never sent to claimants, in any response.
- Model outputs are labelled with their source (`baseline` or a loaded model; `fallback-…` or a real encoder).
- No accuracy or performance numbers are claimed anywhere in the product.
