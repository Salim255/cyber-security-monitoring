# Offline execution and dependency preparation

Runtime does not download assets or make external calls. Angular scripts/styles/fonts
are local; native SVG charts need no chart CDN. Backend startup uses SQLite and starts
only local scheduled work. HTTPX disables environment proxy discovery. No external
identity, SMTP account, vulnerability feeds, telemetry or network access are required.

On an approved connected machine matching the target OS, architecture and Python ABI:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip download --only-binary=:all: -r backend/requirements.lock -d wheelhouse
npm ci --prefix frontend --ignore-scripts
npm run build --prefix frontend
```

Transfer source, matching wheelhouse, the npm cache if rebuilding is required, and the
compiled frontend if using FastAPI static serving. Do not commit native wheels, caches,
node_modules or runtime data. An npm cache must include optional packages for the target
platform (not merely macOS). Prepare it on a matching Linux environment. If any binary
wheel is unavailable, report it and arrange approved matching build tools ahead of time.
Do not attempt to bypass Taiga network restrictions.

In the isolated environment:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --no-index --find-links wheelhouse -r backend/requirements.lock
# Only if rebuilding Angular from a prepared matching npm cache:
npm ci --offline --prefix frontend --ignore-scripts
.venv/bin/python scripts/run.py verify
.venv/bin/python scripts/run.py init
.venv/bin/python scripts/run.py backend
```

For Windows use the virtual environment's Scripts/python.exe path. The Python setup
helper defaults to offline installation and adds --online only with explicit selection.
Copy .env.example to the repository-root .env for local configuration. The backend
loads it automatically regardless of the working directory. Exported variables take
precedence. Set APP_ENV_FILE to an empty string to disable loading or to another path
to select a different file.

The local demonstration uses only loopback requests but is not proof of disconnected
Taiga execution. The target VM and a physically disconnected network have not been tested.
