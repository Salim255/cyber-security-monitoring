# Architecture

This is a local modular-monolith foundation. Separate OS processes run Angular's
development server (4201), Uvicorn (8001), the agent, and optionally aiosmtpd (1025).
All bind or communicate on numeric loopback by default. Compiled Angular can instead
be served by FastAPI, eliminating Node from runtime.

- `backend/app/main.py`: versioned HTTP routing, authentication, authorization, organization-scoped orchestration and SPA serving.
- `backend/app/core/database.py`: SQLAlchemy mappings, repository-root storage resolution, SQLite configuration.
- `backend/app/domain/contracts.py`: strict Pydantic transport schemas.
- `backend/app/infrastructure/repositories/records.py`: bounded organization-scoped record access.
- `backend/app/services/alerts.py`: deterministic evaluation and persistent notification creation.
- `backend/app/services/monitoring.py`: bounded loopback HTTP observations.
- `backend/app/jobs/runtime.py`: SQLite-leased scheduling, queue recovery and retention.
- `backend/app/services/mail.py`: MIME transport with local outbox and bounded loopback SMTP.
- `backend/app/services/preferences.py`: validated profile preferences.
- `backend/migrations`: Alembic schema history.
- `agent/collectors/system.py`: permission-aware, genuine psutil observations.
- `agent/main.py`: bounded durable buffer, authenticated submission, heartbeat, retry and shutdown.
- `frontend/src/app/core`: organization context, token interceptor and HTTP communication.
- `frontend/src/app/features`: lazy authentication and workspace screens.
- `tools/local_mail_receiver`: optional non-relaying development SMTP sink.
- `scripts`: setup, environment checks, lifecycle entry points and isolated demonstration.

SQLite WAL and foreign keys are enabled. Sessions are short-lived per request.
A SQLite lease selects a scheduler across backend processes; use one Uvicorn worker
for this release. MIME outbox filenames use internal numeric delivery IDs.
The lease expires after an interrupted process and is released on graceful shutdown.
SMTP retries are at-least-once; an interruption after SMTP acceptance can duplicate
receipt. This is a known distributed-transaction boundary.

The current implementation deliberately has a small module count. HTTP orchestration
still resides in `main.py`; typed feature records share one JSON-backed
records table. Splitting feature services and normalized feature tables is a required
maintainability milestone before broader commercial development.
