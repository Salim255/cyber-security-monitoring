"""Read-only compatibility checks. Does not install dependencies or probe networks."""

import importlib.metadata, json, os, platform, shutil, socket, sqlite3, subprocess, sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
result = {
    "os": platform.platform(),
    "architecture": platform.machine(),
    "python": sys.version,
    "sqlite": sqlite3.sqlite_version,
    "cpu_count": os.cpu_count(),
    "disk_free_bytes": shutil.disk_usage(root).free,
    "writable_data": os.access(root / "data", os.W_OK),
}
for executable in ["node", "npm"]:
    try:
        result[executable] = subprocess.check_output(
            [executable, "--version"], text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        result[executable] = "unavailable"
result["python_dependencies"] = {}
for line in (root / "backend/requirements.txt").read_text().splitlines():
    package = line.split("==")[0]
    try:
        result["python_dependencies"][package] = importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError:
        result["python_dependencies"][package] = "MISSING"
result["frontend_dependencies_installed"] = (
    root / "frontend/node_modules/@angular/core/package.json"
).exists()
result["ports"] = {}
for port in [4201, 8001, 1025]:
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", port))
            result["ports"][port] = "available"
        except OSError:
            result["ports"][port] = "unavailable or permission denied"
print(json.dumps(result, indent=2))
