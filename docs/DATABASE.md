# Database

## Schema

Tables: `users`, `locations`, `events`, `reports`, `item_features`, `media_files`, `private_evidence`,
`graph_edges`, `matches`, `claims`, `investigations`, `verification_checks`, `agent_events`,
`recovery_codes`, `notifications`, `audit_logs`.

Public report data (`reports`, `item_features`, `media_files`) is kept separate from finder-private data
(`private_evidence`, which stores only salted, keyed token digests).

## Initialisation

On startup the API runs `Base.metadata.create_all`, which creates any missing tables. That is enough for
local SQLite and for a fresh PostgreSQL database.

```powershell
python -m backend.app.seed     # optional demo data
```

## Migrations

**Status: planned.** Alembic is not configured in this release. `create_all` does not alter existing
tables. Before changing a model on a database that holds real data, add Alembic and generate a revision.
Keep a backup first.

## PostgreSQL

Set `DATABASE_URL=postgresql+psycopg://user:password@host:5432/anvis`. The driver is in
`backend/requirements.txt`. This release has not been run against PostgreSQL. Expect minor differences in
type handling. Verify with the test suite pointed at a disposable database before relying on it.

## pgvector

The architecture allows an embeddings table with a pgvector column for candidate retrieval at scale.
It is not created in this release. Candidate matching currently compares each lost report against all open
found items, which is fine for a single campus and not for millions of items.
