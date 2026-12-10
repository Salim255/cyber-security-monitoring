"""Run from repository root: python -m agent.main --credential-file data/agent.json"""

import argparse, json, logging, os, signal, sqlite3, time, uuid
from pathlib import Path
from urllib.parse import urlsplit
import httpx
from agent.collectors.system import Collector


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--credential-file", required=True)
    p.add_argument("--url", default="http://127.0.0.1:8001")
    p.add_argument("--interval", type=float, default=5)
    p.add_argument("--buffer", default="data/agent-buffer.db")
    args = p.parse_args()
    if args.interval < 1:
        p.error("interval must be at least one second")
    url = urlsplit(args.url)
    if url.scheme != "http" or url.hostname not in ["127.0.0.1", "::1"] or url.username:
        p.error("backend must be numeric loopback HTTP")
    credential = Path(args.credential_file)
    if os.name != "nt" and credential.stat().st_mode & 0o077:
        p.error("credential file must have mode 600")
    config = json.loads(credential.read_text())
    path = Path(args.buffer).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE IF NOT EXISTS queue(id TEXT PRIMARY KEY, payload TEXT)")
    collector = Collector()
    running = True
    failures = 0
    last_heartbeat = 0

    def stop(*_):
        nonlocal running
        running = False

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    with httpx.Client(
        base_url=args.url,
        headers={"Authorization": "Bearer " + config["token"]},
        trust_env=False,
        timeout=10,
    ) as client:
        while running:
            started = time.monotonic()
            sample, errors = collector.collect()
            for error in errors:
                logging.warning("collector_error %s", json.dumps(error))
            batch = {"batch_id": str(uuid.uuid4()), "samples": [sample]}
            conn.execute(
                "INSERT INTO queue VALUES (?,?)", (batch["batch_id"], json.dumps(batch))
            )
            conn.execute(
                "DELETE FROM queue WHERE rowid NOT IN (SELECT rowid FROM queue ORDER BY rowid DESC LIMIT 720)"
            )
            conn.commit()
            try:
                for id, payload in conn.execute(
                    "SELECT id,payload FROM queue ORDER BY rowid LIMIT 20"
                ).fetchall():
                    result = client.post(
                        "/api/v1/ingestion/metrics",
                        content=payload,
                        headers={"Content-Type": "application/json"},
                    )
                    if result.status_code == 401:
                        logging.error("agent_credential_rejected")
                        running = False
                        break
                    if result.status_code == 422:
                        logging.error(
                            "buffered_sample_rejected; dropping invalid batch"
                        )
                        conn.execute("DELETE FROM queue WHERE id=?", (id,))
                        conn.commit()
                        continue
                    result.raise_for_status()
                    conn.execute("DELETE FROM queue WHERE id=?", (id,))
                    conn.commit()
                failures = 0
            except httpx.HTTPError:
                failures += 1
                logging.warning("submission_failed; buffered locally")
            wait = max(
                args.interval, min(60, 2 ** min(failures, 6)) if failures else 0
            ) - (time.monotonic() - started)
            deadline = time.monotonic() + max(0, wait)
            while running and time.monotonic() < deadline:
                if time.monotonic() - last_heartbeat >= 15:
                    try:
                        response = client.post(
                            "/api/v1/agents/" + str(config["id"]) + "/heartbeat"
                        )
                        response.raise_for_status()
                        last_heartbeat = time.monotonic()
                    except httpx.HTTPError:
                        last_heartbeat = time.monotonic()
                        logging.warning("heartbeat_failed")
                time.sleep(min(0.2, max(0, deadline - time.monotonic())))
    conn.close()


if __name__ == "__main__":
    main()
