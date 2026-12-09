# Architecture

## Components

```
React SPA ──► /api (FastAPI) ──► SQLAlchemy ──► SQLite (demo) / PostgreSQL (production)
                   │
                   ├── routers/      HTTP, authentication, role checks, rate limits
                   ├── services/     business workflows (matching, claims, recovery, media, audit)
                   ├── serializers   per-viewer response shapes (what each role may see)
                   ├── intelligence/ deterministic scoring, feature extraction, visual encoders
                   └── agents/       deterministic agents sequenced by the Supervisor
```

`intelligence/` and `agents/` are pure Python with no database access. The service layer
persists their outputs. This keeps them unit-testable and lets a model or LangGraph replace them.

## Matching pipeline

For a lost report `L` and each open found report `F` (excluding the same reporter):

| Component | Source | Range |
|---|---|---|
| visual | image similarity (fallback hash + histogram, or OpenCLIP if loaded) | 0–1 |
| text | token Jaccard over canonical tokens | 0–1 |
| category | exact / same family / other / unrelated | 0–1 |
| location | same location / same zone / different | 0–1 |
| time | found after loss, decaying over 7 days; found before loss is a contradiction | 0–1 |
| attributes | colour, brand and identifying digits matched; disagreements are contradictions | 0–1 |

**Baseline score** = Σ wᵢ · cᵢ with weights normalised to sum to 1 (defaults: visual 0.30, text 0.25,
category 0.15, location 0.15, time 0.10, attributes 0.05). Override with `MATCH_WEIGHTS_JSON`.

**Contradiction penalty:** the score is multiplied by 0.8 for each contradiction (for example, the
colours differ). Penalties are shown in the explanation, so the reasoning is visible.

**Fusion model:** if `FUSION_MODEL_PATH` points at a TorchScript module that loads, it replaces the
weighted sum (still penalised). Its input is the six components in the order of `COMPONENTS`. No trained
model is shipped, and the source is reported as `fusion:<name>`.

Every match stores `scoring_source` and `visual_source`. The UI displays both.

## Active Evidence Discovery (investigation)

1. **Identify matching attributes** between the claimant's statement and the public item record.
2. **Identify missing evidence** (for example, the claimant has not described the colour).
3. **Identify contradictions** (for example, the claimant says red and the record says black).
4. **Generate safe questions.** Finder-authored private questions are validated to contain no words
   from their answer. Generic prompts are added for missing public attributes.
5. **Collect private answers.** The claimant answers. Only the digests are compared.
6. **Update the assessment.** Verification, critic and triage results are stored.
7. **Escalate.** Critic flags (for example, the claimant is the finder, or claims are bursting) route
   the claim to `escalated`. Otherwise it goes to `awaiting_admin_review`.

**Verification comparison.** Each private answer is reduced to HMAC-SHA256 digests of its meaningful tokens,
salted per record and keyed with the server secret. A claimant answer is scored by F1 of precision and
recall over those digests. A pass needs F1 ≥ 0.75. This prevents a claimant from passing with a few words
alone.

**Never automatic.** No agent returns an approval. Approval is a staff action, and it requires an answered
claim. Escalated claims also require a written reviewer note.

## Agents

| Agent | Role | Output visibility |
|---|---|---|
| Supervisor | sequences agents, routes to next status | admin |
| Vision | dominant colours from the image histogram | admin |
| Description | attribute and feature extraction for ItemFeature rows | admin |
| Matching | pair scoring with explanations | admin |
| Location and Time | location and time compatibility | admin |
| Graph Intelligence | degree, co-located reports, candidate links (heuristic) | admin |
| Investigation | attributes, gaps, contradictions, questions | admin, plus claimant prompts |
| Verification | grades answers without revealing them | admin (claimant sees "answered") |
| Fraud and Critic | advisory flags, escalation recommendation | admin |
| Recovery | pickup guidance (does not issue codes) | admin |

Each action writes an `agent_events` row. Rows with `visibility="claimant"` carry only a `message`.

**LangGraph integration point.** `agents/supervisor.py` is the single entry point. A LangGraph
`StateGraph` can wrap its methods as nodes without changing the services. This is not built in this release.

## Graph model

Nodes are `report:<id>`, `location:<id>` and `event:<id>`, where an event is a location on a given day.
Edges: `reported_at`, `occurred_on`, `candidate_for`. The Graph agent derives degree, co-located reports
and candidate links. These are heuristic features. **No GNN is trained.**

## Visibility rules (summary)

- Lost reports: owner and staff only.
- Found reports: anyone signed in, only while `open`. Owner and staff always.
- Private questions: finder of that item, and staff. Answers are never stored in plaintext.
- Claimant: sees prompts, question text and whether each is answered. Never grades, scores or matched
  token counts.
- Staff: sees everything, including the claimant statement and the critic flags.
- Recovery codes: returned once, on approval. Only a keyed hash is stored.
