"""Local process entry points; execute from any working directory."""

import argparse, os, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument(
    "command",
    choices=["init", "backend", "frontend", "agent", "smtp", "test", "verify", "demo"],
)
args, extra = p.parse_known_args()
commands = {
    "init": [
        sys.executable,
        "-m",
        "alembic",
        "-c",
        "backend/alembic.ini",
        "upgrade",
        "head",
    ],
    "backend": [
        sys.executable,
        "-m",
        "uvicorn",
        "backend.app.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8001",
        "--workers",
        "1",
    ],
    "frontend": ["npm", "start", "--prefix", "frontend"],
    "agent": [sys.executable, "-m", "agent.main"],
    "smtp": [sys.executable, "-m", "tools.local_mail_receiver.main"],
    "test": [sys.executable, "-m", "pytest", "-q", "backend/tests", "agent/tests"],
    "verify": [sys.executable, "scripts/verify_environment.py"],
    "demo": [sys.executable, "scripts/offline_demo.py"],
}
try:
    sys.exit(subprocess.call(commands[args.command] + extra, cwd=ROOT))
except KeyboardInterrupt:
    sys.exit(130)
