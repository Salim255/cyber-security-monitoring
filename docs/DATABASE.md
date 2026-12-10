# Database

Default: `data/cybersecurity.db`, resolved from the repository root regardless of cwd.
APP_DATA_DIR accepts an absolute path or a repository-relative path. DATABASE_URL is
an advanced SQLAlchemy override; this release supports SQLite only.

SQLite enables foreign keys, WAL and a five-second busy timeout. UTC epoch seconds
are used for sessions, observations, events and queue scheduling.

Tables: users, sessions, organizations, memberships, records, agents, batches, metrics,
worker_leases, authentication_events, plus Alembic's version table. Unique constraints
protect user email, organization membership and (agent_id, batch_id). Metrics index
timestamps; records index organization, kind and creation time.

Typed record kinds: assets, monitors, checks, alert-policies, alerts, alert-occurrences,
recipients, notification-policies, templates, deliveries, events. These are currently
validated JSON documents, not independent relational tables. Asset references in agents
and metrics point to records; application services verify kind and organization.
Relationships inside JSON are application-enforced. Normalizing these is planned.

```sh
.venv/bin/python -m alembic -c backend/alembic.ini upgrade head
.venv/bin/python -m alembic -c backend/alembic.ini current
```

0001 creates the core schema. 0002 adds scheduler leases and authentication audit.
Back up the complete data directory only after stopping writers, or use SQLite's
backup API. Copying an active database file without WAL can lose committed data.
Retention defaults to seven days for metrics and batch markers. Other history currently
requires manual administrative retention planning; there is no automatic unlimited
metric accumulation, but checks/mail/events still need bounded retention work.
