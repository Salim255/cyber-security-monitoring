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
.venv/bin/python scripts/run.py backend
```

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
.venv/bin/python scripts/run.py backend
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
EMAIL_TRANSPORT=local_smtp .venv/bin/python scripts/run.py backend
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
