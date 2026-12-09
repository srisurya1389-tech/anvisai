# API

Base path `/api`. Authenticate with `Authorization: Bearer <token>`. Interactive docs at `/docs`.

| Method | Path | Who | Purpose |
|---|---|---|---|
| GET | `/health` | public | liveness |
| GET | `/system/model-status` | public | which encoders and scoring mode are active |
| POST | `/auth/register` | public (rate limited) | `role` is `owner` or `finder` only |
| POST | `/auth/login` | public (rate limited) | returns JWT |
| GET | `/auth/me` | signed in | current user |
| POST | `/reports` | owner (lost) / finder (found) | multipart: fields, `files[]`, `private_evidence` JSON |
| GET | `/reports` | signed in | browse open **found** items; `q`, `category`, `location` |
| GET | `/reports/mine` | signed in | your reports |
| GET | `/reports/{id}` | owner, reporter, staff, or open found item | public view |
| GET | `/reports/{id}/private-evidence` | finder of that item, staff | questions only, never answers |
| POST | `/reports/{id}/private-evidence` | finder of that item | add a safe question and answer |
| POST | `/reports/{id}/matches/run` | owner of an open lost report, staff | runs matching, returns ranked list |
| GET | `/reports/{id}/matches` | owner, staff | stored matches |
| GET | `/matches/{id}` | owner, staff | match detail |
| POST | `/matches/{id}/claims` | owner of the lost report (rate limited) | `{statement}` opens a claim and investigation |
| GET | `/claims` | signed in | your claims |
| GET | `/claims/{id}` | claimant, staff | claimant view or full staff view |
| POST | `/claims/{id}/answers` | claimant (rate limited) | `{answers: {check_id: text}}`, once |
| GET | `/claims/{id}/timeline` | claimant (sanitised), staff (full) | agent activity |
| POST | `/recoveries/confirm` | staff, or finder of the matched item | `{claim_id, code}` |
| GET | `/media/{id}` | per report visibility | authorised image bytes |
| GET | `/notifications` | signed in | your notifications |
| POST | `/notifications/{id}/read` | owner of notification | mark read |
| GET | `/admin/dashboard` | staff | counts |
| GET | `/admin/reports?status=` | staff | review queue |
| POST | `/admin/reports/{id}/review` | staff | `{decision: approve|reject, note}` |
| GET | `/admin/claims?status=` | staff | claims queue |
| GET | `/admin/claims/{id}` | staff | full investigation |
| POST | `/admin/claims/{id}/decision` | staff | `{decision, note}`; approval returns `recovery_code` once |
| GET | `/admin/audit` | staff | audit log |
| GET | `/admin/agent-events` | staff | agent timeline |
| GET | `/admin/evaluation` | staff | observed counts, no accuracy claims |

## Error format

FastAPI standard: `{"detail": "message"}`. Status codes: 401 unauthenticated, 403 wrong role, 404 not
visible to you (used instead of 403 for objects you may not know exist), 409 state conflict, 413 file too
large, 415 unsupported file type, 422 validation, 429 rate limited.

## Example: approve and issue a code

```http
POST /api/admin/claims/12/decision
Authorization: Bearer <staff token>
Content-Type: application/json

{"decision": "approve", "note": "Identity checked at the desk."}
```

Response includes `"recovery_code": "A1B2C3-D4E5F6"`. This value is shown once. Store it nowhere.
