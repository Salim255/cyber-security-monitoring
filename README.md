# Sentinel Local

Offline-first defensive infrastructure monitoring foundation (0.1.0 development).
Angular standalone frontend, FastAPI backend, SQLite, and an ordinary-user Python agent.
No external accounts, cloud services, telemetry, containers, or runtime downloads.

## Start locally

From the repository root, using Python 3.9+ and Node 20.19+:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python scripts/setup.py --online
.venv/bin/python scripts/run.py init
source .venv/bin/activate
fastapi dev backend/app/main.py --host 127.0.0.1 --port 8001
```

From inside `backend/`, the equivalent command is `fastapi dev --host 127.0.0.1 --port 8001`.
For execution without automatic reload, use `fastapi run backend/app/main.py --host 127.0.0.1 --port 8001` from the repository root.
The Uvicorn equivalent is `uvicorn backend.app.main:app --host 127.0.0.1 --port 8001`.
`uvicorn main:app` refers to a root-level main module that this repository does not have.

In another terminal:

```sh
npm start --prefix frontend
```

Open http://127.0.0.1:4201. Register a local account with a password of at least
12 characters, create an organization, create an authorized asset, and enroll an agent.
Save the enrollment JSON shown once to `data/agent.json`, then:

```sh
chmod 600 data/agent.json
.venv/bin/python scripts/run.py agent --credential-file data/agent.json
```

The agent collects actual local OS measurements every five seconds. Choose the asset
in Metric explorer. Unsupported and denied measurements remain unavailable.
Stop each foreground process with Ctrl+C. Windows uses `.venv\Scripts\python.exe`;
restrict credential file access with Windows ACLs instead of chmod.

## Build and run without the development server

```sh
npm run build --prefix frontend
fastapi run backend/app/main.py --host 127.0.0.1 --port 8001
```

The backend serves the compiled SPA at http://127.0.0.1:8001. No Node process is
needed at runtime after building. OpenAPI is available at `/docs`.

## Validate

```sh
.venv/bin/python scripts/run.py verify
.venv/bin/python scripts/run.py test
npm test --prefix frontend
.venv/bin/python scripts/run.py demo
```

The demo uses a temporary database and actual system measurements. It runs only
loopback HTTP, generates local MIME messages, checks recovery, restarts the backend,
and removes its temporary records. It never creates demonstration data in your workspace.

## Email

Default `local_outbox` writes MIME files to `data/outbox`; inspect them in Local outbox.
For actual local SMTP testing, start the sink, then start the backend with the transport:

```sh
.venv/bin/python scripts/run.py smtp
EMAIL_TRANSPORT=local_smtp fastapi dev backend/app/main.py --host 127.0.0.1 --port 8001
```

The development sink binds 127.0.0.1:1025 and never relays. Its received MIME files
are in `data/smtp-inbox`; the authenticated inbox API correlates receipts with deliveries.
SMTP acceptance is not external delivery. External SMTP is intentionally unavailable.

## Status and documentation

The functional foundation supports local identity, organization isolation and roles,
assets, agents, metrics, loopback HTTP monitors, deterministic alerts, local email,
and persistence. It is not a completed commercial release. See
[implementation report](docs/IMPLEMENTATION_REPORT.md),
[functional status](docs/FUNCTIONAL_REQUIREMENTS.md),
[security model](docs/SECURITY_MODEL.md), and
[offline preparation](docs/OFFLINE_EXECUTION.md).

Taiga has not been tested. Native wheels and npm caches must be prepared for the
target OS and CPU architecture before entering the disconnected environment.
Never copy the macOS virtual environment to Linux or commit collected data or credentials.

## Local bootstrap account

The repository-root `.env` is loaded automatically, including when starting Uvicorn
from `backend/`. Enable `BOOTSTRAP_ADMIN_ENABLED` and set `BOOTSTRAP_ADMIN_EMAIL` and
`BOOTSTRAP_ADMIN_PASSWORD` there to create a local account and an owned Local workspace
on startup after migrations. Passwords are hashed with Argon2. If the email already
exists, startup leaves its password and memberships unchanged. A fresh migrated database
is seeded again. `.env` is ignored by Git; `.env.example` contains no credentials.

## Landing page and first dashboard action

The public landing page is at `/`. Signing in selects an accessible organization and
opens `/dashboard`; accounts without an organization open the organization setup page.
On the dashboard, choose **Set up & run health check** to explicitly authorize an
on-demand GET check of this backend's loopback health endpoint. This creates a local
service asset and monitor, saves the actual status/latency, and displays the persisted
check history. **Run health check** repeats it without creating another monitor.
Owners and Administrators can use this action. It needs no monitoring agent.

The dashboard refreshes persisted records every five seconds. Enroll and start an agent
for CPU, memory, disk, network throughput and a selectable 15-minute history chart.
Missing measurements remain unavailable and older observations are marked stale.
