"""Genuine isolated loopback demonstration. No remote access or host stress."""

import json, os, socket, subprocess, sys, tempfile, time
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent.collectors.system import Collector


def main():
    with tempfile.TemporaryDirectory(prefix="sentinel-demo-") as folder:
        env = {**os.environ, "APP_DATA_DIR": folder, "EMAIL_TRANSPORT": "local_outbox"}
        subprocess.run(
            [
                sys.executable,
                "-m",
                "alembic",
                "-c",
                "backend/alembic.ini",
                "upgrade",
                "head",
            ],
            cwd=ROOT,
            env=env,
            check=True,
        )
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        process = None

        def start():
            child = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "backend.app.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                    "--log-level",
                    "error",
                ],
                cwd=ROOT,
                env=env,
                stdout=subprocess.DEVNULL,
            )
            for _ in range(100):
                try:
                    if client.get("/api/v1/health").status_code == 200:
                        return child
                except httpx.HTTPError:
                    pass
                if child.poll() is not None:
                    raise RuntimeError("Backend failed to start")
                time.sleep(0.1)
            child.terminate()
            child.wait()
            raise RuntimeError("Startup timeout")

        def request(method, path, body=None, headers=None):
            r = client.request(method, "/api/v1/" + path, json=body, headers=headers)
            r.raise_for_status()
            return r.json()

        with httpx.Client(
            base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=10
        ) as client:
            try:
                process = start()
                credentials = {
                    "email": "demo@example.test",
                    "password": "isolated-demo-password",
                    "name": "Local demo",
                }
                request("POST", "auth/register", credentials)
                token = request("POST", "auth/login", credentials)["token"]
                client.headers["Authorization"] = "Bearer " + token
                org = request(
                    "POST", "organizations", {"name": "Isolated offline demonstration"}
                )
                client.headers["X-Organization-Id"] = str(org["id"])
                asset = request(
                    "POST",
                    "assets",
                    {
                        "name": "Authorized local runtime",
                        "authorization": "Explicit local demonstration authorization",
                    },
                )
                agent = request("POST", "agents/register", {"asset_id": asset["id"]})
                recipient = request(
                    "POST",
                    "notifications/recipients",
                    {"email": "operator@example.test", "authorized": True},
                )
                request(
                    "POST",
                    "notifications/policies",
                    {
                        "name": "Demo warning policy",
                        "recipient_id": recipient["id"],
                        "severities": ["warning"],
                    },
                )
                rule = {
                    "name": "Safe memory observation",
                    "asset_id": asset["id"],
                    "metric": "memory_percent",
                    "threshold": 0,
                    "operator": ">=",
                    "duration": 0,
                    "severity": "warning",
                }
                policy = request("POST", "alert-policies", rule)
                collector = Collector()
                collector.collect()
                time.sleep(0.2)
                sample, errors = collector.collect()
                if "memory_percent" not in sample["values"]:
                    raise RuntimeError(
                        "Memory measurement unavailable: " + json.dumps(errors)
                    )
                ah = {"Authorization": "Bearer " + agent["token"]}
                request(
                    "POST",
                    "ingestion/metrics",
                    {"batch_id": "genuine-1", "samples": [sample]},
                    ah,
                )
                alert = request("GET", "alerts")[0]
                request("POST", f"alerts/{alert['id']}/acknowledge")
                rule["operator"] = ">"
                rule["threshold"] = 100
                request("PATCH", f"alert-policies/{policy['id']}", rule)
                time.sleep(0.2)
                sample, _ = collector.collect()
                request(
                    "POST",
                    "ingestion/metrics",
                    {"batch_id": "genuine-2", "samples": [sample]},
                    ah,
                )
                for _ in range(60):
                    deliveries = request("GET", "notifications/deliveries")
                    if len(deliveries) == 2 and all(
                        r["status"] == "stored_locally" for r in deliveries
                    ):
                        break
                    time.sleep(0.1)
                assert len(deliveries) == 2 and all(
                    r["status"] == "stored_locally" for r in deliveries
                )
                assert (
                    "text/html"
                    in request(
                        "GET", f"notifications/local-inbox/{deliveries[0]['id']}"
                    )["mime"]
                )
                process.terminate()
                process.wait(timeout=10)
                process = start()
                assert (
                    len(request("GET", f"metrics/series?asset_id={asset['id']}")) == 2
                )
                assert request("GET", f"alerts/{alert['id']}")["status"] == "resolved"
                print(
                    json.dumps(
                        {
                            "result": "PASS",
                            "actual_metric_types": sorted(sample["values"]),
                            "persisted_observations": 2,
                            "alert": "acknowledged then recovered",
                            "mime_messages": len(deliveries),
                            "restart_persistence": True,
                            "network_scope": "numeric loopback only",
                            "storage": "isolated temporary directory removed after run",
                            "collector_errors": errors,
                        },
                        indent=2,
                    )
                )
            finally:
                if process and process.poll() is None:
                    process.terminate()
                    process.wait(timeout=10)


if __name__ == "__main__":
    main()
