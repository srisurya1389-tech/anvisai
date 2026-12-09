# Threat model

Scope: the ANVIS AI API, database, uploads, and the React client. Assets: personal details of owners and
finders, finder-private verification evidence, recovery codes, and the integrity of ownership decisions.

## Trust boundaries

Internet → API (JWT auth) → database and upload storage → staff console. The model and agents run
inside the API process and do not call external services.

## Threats and mitigations

| # | Threat | Mitigation in this build | Residual risk |
|---|---|---|---|
| T1 | Credential stuffing or brute force | bcrypt (cost 12), per-IP sliding-window rate limit on login and register | In-memory limiter; use a shared store and account lockout at scale |
| T2 | Forged or tampered token | HS256 JWT verified on every request; role re-read from the database | Use a 32+ byte random `SECRET_KEY`; rotate on suspicion |
| T3 | Privilege escalation via registration | Registration accepts only `owner` or `finder`; admin only by bootstrap | Bootstrap password must be strong |
| T4 | Cross-user data access (IDOR) | Server-side ownership checks on every object route; 404 for unseen objects | Review new routes when adding features |
| T5 | Claimant learns finder's private answer | Answers stored as salted keyed digests; questions validated to contain no answer words; claimant sees only "answered" | Claimant can still probe by guessing (rate limited). Staff review remains mandatory |
| T6 | Oracle attack on verification (learning pass/fail) | Claimant never sees grades or scores; answers accepted once per claim | Timing differences are not analysed |
| T7 | Model output treated as proof | Labels: "triage signal", no approval path in any agent; approval needs staff and answers | Staff over-reliance is a human-process risk; train staff |
| T8 | Malicious upload (malware, polyglot, decompression bomb) | Magic-byte check, Pillow verification, 5 MB cap, server-generated names, no user path input, authorised serving with `nosniff` | Images are not re-encoded; add a scanner (for example Cloud Armor / ClamAV) for production |
| T9 | Path traversal on media | Stored name is a UUID; served only by lookup of an id, never by path | None known |
| T10 | Recovery code guessing | 48-bit random code, keyed hash, 5 attempts, 72 h expiry, single use, revoked on re-issue | Offline brute force is impossible without the server secret |
| T11 | Recovery code leakage in logs or database | Code shown once in the approval response; only keyed hash stored; never logged | The admin's screen or channel could leak it; deliver in person |
| T12 | Abuse: claim bursts or self-claims | Critic flags self-claims and bursts; rate limit on claim creation and answers | Thresholds are heuristic |
| T13 | Injection (SQL, XSS) | SQLAlchemy parameterised queries; React escapes output; no raw HTML rendering | Review any future rich-text feature |
| T14 | Information leakage in errors | Generic 401 messages; no stack traces in responses | Set `APP_ENV=production` and review logs |
| T15 | Secrets in source control | `.env` git-ignored; `.env.example` has placeholders; production refuses the default secret | Scan repositories before publishing |
| T16 | Audit tampering | Audit entries are written in the same transaction as the action | Ship logs to an append-only store in production |
| T17 | Clickjacking and MIME sniffing | `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy` | Add a strict CSP at the edge |
| T18 | Denial of service | Upload and form size caps, rate limits | Use a managed edge (Cloud Run, Cloud Armor) |
| T19 | Demo accounts left enabled | Demo passwords are only created by the seed script | Remove demo accounts before any real use |

## Privacy notes

- Finder identity is never shown to claimants. Claimant identity is only shown to staff.
- Notifications to finders say a claim was submitted, not who submitted it.
- Lost-report photos are visible only to the owner and staff.
- Deleting personal data (right to erasure) is not implemented. Planned.

## Out of scope for this release

Payment, cross-institution data sharing, facial recognition of people in photos (not implemented, and
the system does not analyse people), and multi-tenant isolation.
