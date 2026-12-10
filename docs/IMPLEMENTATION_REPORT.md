# Implementation report — 0.1.0 development foundation

## 1. Implemented functionality

Local authentication, organization membership/isolation, asset lifecycle, standalone
agent enrollment/revocation, genuine OS collection, durable metrics, local availability
checks, deterministic alerts and recovery, persistent MIME notification queue, local
outbox and SMTP sink. No hardcoded operational statistics or external runtime services.
The full requested V0.1 acceptance list is not yet complete; see FUNCTIONAL_REQUIREMENTS.

## 2. Repository structure

```text
backend/
  app/
    core/database.py
    domain/contracts.py
    infrastructure/repositories/records.py
    services/{alerts,monitoring,mail,preferences}.py
    jobs/runtime.py
    main.py
  migrations/{env.py,versions/}
  tests/
  alembic.ini
  pyproject.toml
  requirements{.txt,.lock,-dev.txt}
agent/
  collectors/system.py
  tests/
  main.py
frontend/
  src/app/{core,features,app.ts,app.css,app.routes.ts}
  src/{main.ts,styles.css,index.html}
  angular.json
  package.json
  package-lock.json
  proxy.json
  browser-smoke.mjs
scripts/{run,setup,verify_environment,offline_demo}.py
tools/local_mail_receiver/main.py
docs/
data/.gitkeep
.env.example
.gitignore
README.md
```

## 3–4. Versions and dependency inventory

Python 3.9.2 and Node 20.19.5 were available. Angular framework 20.3.36 and CLI/build
20.3.43, TypeScript 5.9.3, RxJS 7.8.2. FastAPI 0.128.8, Uvicorn 0.39.0,
SQLAlchemy 2.0.49, Alembic 1.16.5, Pydantic 2.13.1, Argon2 25.1.0,
psutil 7.2.2, HTTPX 0.28.1, pytest 8.4.2 and aiosmtpd 1.4.6.
Direct and transitive dependencies are pinned in requirements files/package-lock.
See TECHNOLOGY_STACK for native-binary and test-tool requirements.

## 5–7. Database entities, relationships and migrations

Users, hashed sessions, organizations, unique memberships, agents, deduplicated batch
markers, metrics, authentication audit and scheduler leases are SQLAlchemy tables.
Assets, monitors/checks, rules, alerts/occurrences, recipients/policies/templates,
deliveries and events are validated JSON-backed typed records. This is a material
normalization limitation. See DATABASE and ENTITY_RELATIONSHIPS for actual FKs and ERD.
Alembic migrations executed successfully through 0002 (head).

## 8–9. API and Angular pages

Versioned API groups: health, auth/users, organizations/members, assets, agents,
ingestion/metrics, monitors, alert-policies/alerts, notifications and dashboard.
API.md documents implemented verbs, headers, bounds and cursors. Running OpenAPI is
authoritative. SPA routes include login/register, organizations, overview, infrastructure,
assets/detail, agents/detail, metrics, monitoring/detail, alerts/detail, rules,
notifications/queue/history/inbox and profile/organization/email settings. Some detail
views still show structured JSON rather than finished dedicated UX.

## 10–11. Agent and actual metric types

Ordinary-user collector, hashed revocable credentials, batch retry/backoff, bounded
SQLite queue, heartbeat and graceful shutdown. CPU total/per-core/count/frequency;
memory total/used/available/percentage and swap; disk capacity/usage/read/write counters;
network byte/packet counters and reset-aware rates; host OS/architecture/hostname,
uptime/boot time; interface states and up to 100 readable process names/PIDs/status/resource
readings. Null/absent readings and error classes explicitly represent unavailable data.

## 12. Alerts

CPU/memory/disk thresholds, heartbeat timeout and monitor availability; comparison,
duration, severity, enablement, deduplication, occurrences, acknowledgement, resolution,
recovery and user-stamped transitions. Ordinary utilization is not labeled an attack.

## 13. Email

Authorized recipients, severity routing, safe templates, actual multipart MIME,
persistent queue/claims/attempts/retries, atomic local outbox, loopback SMTP and a
non-relaying sink. Inspect generated and correlated received MIME using the inbox API.
Stored, SMTP-accepted and actually received states are distinguished. External SMTP
is deferred and not required. Exactly-once arbitrary SMTP delivery is not claimed.

## 14. Security controls

Argon2id, token hashing/expiry/revocation, server-side organization checks and role gates,
agent least privilege, bounded/finite ingestion, time/query limits, local-only target
validation, no redirects/proxy discovery, escaped HTML, header-injection rejection,
private credential file checks, no command-line/environment collection, and ignored
runtime data. See SECURITY_MODEL for the remaining hardening work.

## 15–16. Actual tests and offline validation

12 Python tests and 5 Angular TestBed tests passed; the Angular production build and
migrations succeeded. Isolated genuine-metric demo and installed-Chrome workflow passed.
The demo verified recovery, actual MIME files and restart persistence. The browser
workflow ran a standalone agent and displayed persisted metrics without runtime errors.
Production npm audit returned zero findings; development-tool advisories remain.
Runtime workflows used loopback only. No physically disconnected Taiga test was performed.
See TESTING for commands, scope and limitations.

## 17. Exact startup commands

```sh
.venv/bin/python scripts/run.py init
.venv/bin/python scripts/run.py backend
npm start --prefix frontend
# After enrolling and securely saving the returned id/token JSON:
chmod 600 data/agent.json
.venv/bin/python scripts/run.py agent --credential-file data/agent.json
# Optional local SMTP:
.venv/bin/python scripts/run.py smtp
# Start backend with EMAIL_TRANSPORT=local_smtp to use it.
```

README covers dependency setup, compiled serving and Windows path equivalents.
Foreground processes stop with Ctrl+C; no services are installed.

## 18–20. Limitations, Taiga and next milestone

Typed feature-table normalization, richer feature-specific UI, comprehensive role/audit
coverage, fully bounded history retention, load/crash validation and more complete
notification administration remain. Development-tool npm findings need a compatible
build-environment upgrade. Taiga is untested; prepare matching wheels/npm cache and
validate ordinary-user capabilities in the actual VM. Next milestone: finish the
functional gap matrix and normalized persistence, then run target-Linux offline
installation and acceptance tests. No commits or pushes were performed.
