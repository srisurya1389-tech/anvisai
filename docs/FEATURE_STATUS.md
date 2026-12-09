# Feature status

Legend: **Done** = implemented and covered by tests or an end-to-end check. **Partial** = implemented
with a stated limitation. **Planned** = not implemented; an interface may exist.

## Working end to end

| Feature | Status | Notes |
|---|---|---|
| Registration and login (bcrypt, JWT) | Done | Owner or finder at sign-up; admin only via bootstrap |
| Role-based access control | Done | Role read from the database on every request |
| Lost-item and found-item reporting | Done | Owners report lost; finders report found |
| Image upload | Done | Magic-byte type check, 5 MB limit, server-generated filenames |
| Categories, location, approximate time | Done | Future times rejected |
| Browse and search (found items) | Done | Text, category and location filters |
| Moderation: admin approve or reject reports | Done | New reports are invisible until approved |
| Candidate matching | Done (baseline) | Transparent weighted score, see ARCHITECTURE.md |
| Match ranking and explanations | Done | Each explanation lists the signals used |
| Claim submission | Done | One active claim per found item |
| Ownership verification questions | Done | Finder-authored, validated not to contain their answers |
| Private evidence collection | Done | Salted, keyed token digests; never plaintext |
| Claimant answers and triage | Done | Claimant sees "answered", never pass/fail |
| Investigation status tracking | Done | Status, prompts, questions, sanitised timeline |
| Staff decision (approve or reject) | Done | Approval requires answers; escalated claims need a note |
| One-time recovery codes | Done | Keyed hash only, 72 h default expiry, attempt limit, single use |
| Recovery confirmation | Done | By staff or the matched item's finder |
| Notifications | Done | In-app list with read state |
| Audit logging | Done | Logins, decisions, reports, failed recovery attempts |
| Admin dashboard, agent timeline, evaluation | Done | Evaluation reports observed counts only |
| Rate limiting | Partial | In-memory, single instance. Use Redis for scale |
| Demo mode (seeded, labelled [DEMO]) | Done | Works without paid keys |

## Partial or planned

| Feature | Status | What is needed |
|---|---|---|
| Visual similarity with a real model (OpenCLIP) | Planned | `requirements-ml.txt`, network access for weights, `VISUAL_MODEL_ENABLED=true`. Code path exists but was not run in this build |
| Text embeddings (Sentence Transformers) | Planned | Encoder not integrated. Fallback is token Jaccard |
| Custom PyTorch multimodal fusion model | Planned (interface only) | Train a model, export TorchScript, set `FUSION_MODEL_PATH`. None is shipped |
| Graph Neural Network | Planned | Graph edges are recorded; GNN is not trained. Features are heuristic |
| LangGraph orchestration | Planned | Supervisor is deterministic; LangGraph wrapper is a documented integration point |
| LLM-based description and investigation agents | Planned | Needs API credentials; current agents are deterministic |
| Alembic migrations | Planned | Tables created with `create_all` on startup (see DATABASE.md) |
| PostgreSQL / pgvector embeddings table | Partial | PostgreSQL driver and compose service provided; pgvector not enabled. Not run against PostgreSQL in this build |
| Object storage for uploads (GCS) | Planned | Uploads currently use local disk (ephemeral on Cloud Run) |
| Email or SMS notifications | Planned | In-app only today |
| Multi-factor authentication | Planned | |
| Passwordless or SSO sign-in | Planned | |

## Honest limitations of the baseline

- Fallback image similarity uses an average hash plus a colour histogram. It is weak on plain,
  uniform photographs, where it can report high similarity for similar-coloured images.
- Text similarity is token overlap with a small synonym map. It does not understand meaning.
- Verification answers are compared by token overlap (F1). A knowledgeable impostor can still pass
  if they know the words. Staff review remains mandatory.
- The triage priority is a heuristic. It is not an accuracy metric.
