# Functional requirement status

This is an executable foundation, not full V0.1 acceptance. See the implementation
report and OpenAPI for the actual implemented scope.

| Requirement | Implemented | Remaining work |
|---|---|---|
| FR-01 identity | Register/login/logout, Argon2, expiration, profile/preferences, auth audit | Password change/reset, throttling, broader UI preferences |
| FR-02 organizations | Create/select/rename, owner transaction, memberships, five roles, isolation | Role editing/removal and owner transfer UI |
| FR-03 assets | Register/edit/archive/search, authorization, type/environment/criticality/owner, detail, health | Structured authorization entities and richer filtering |
| FR-04 agent | Enrollment/revocation, heartbeat, bounded SQLite buffer, backoff, errors, shutdown | Remote configuration application, explicit capability registry |
| FR-05 metrics | CPU/memory/swap/disk/network/system, per-core, interfaces, readable processes | Multiple mountpoints and process-history UI |
| FR-06 ingestion | Strict schemas, finite values, organization binding, batch dedup, timestamp bounds, retention | Rollups, cursor queries, concurrent duplicate race handling |
| FR-07 dashboard | Persisted counts, actual latest resource health, SVG history, empty states | More integrated availability/mail/event panels |
| FR-08 history | Bounded windows, actual observations, summary min/max/avg/count, stale latest | Time-aware gap rendering and rollups |
| FR-09 services | Authorized loopback GET/HEAD, timeouts, intervals, history, redirect rejection | Explicit authorization allowlists and configurable failure counts |
| FR-10 engine | Resource, heartbeat and service rules; duration, dedup, occurrence count/history, recovery | Separate recovery-rule type and richer policy routing |
| FR-11 alerts | Lists/detail, search/severity/status/asset filtering, transitions/timeline | Dedicated related-metric/email panels and full history pagination |
| FR-12 notifications | Recipients, severity policy, templates, MIME, queue, retries, outbox, local SMTP | External SMTP intentionally deferred; normalized attempts and exactly-once receipt |
| FR-13 local SMTP | aiosmtpd loopback sink, MIME/metadata persistence, receipt correlation | Inbox list receipt enrichment, robust deduplication |
| FR-14 notification UI | Policies/recipient creation, queue/history, MIME inspection, template preview | Recipient edit/delete, retry button and transport editor |
| FR-15 operations | Health, mode/version, SQLite persistence, audit, worker lease and cleanup | Full retention coverage, structured log formatter and audit completeness |

Deferred long-term scope remains excluded: distributed agents, scanning, vulnerability
feeds, log centralization, file integrity, incident management, reporting and escalation.
