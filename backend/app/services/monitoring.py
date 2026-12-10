"""Authorized local HTTP observations. Targets are validated by the API."""

import json, time
import httpx
from ..infrastructure.repositories.records import add
from .alerts import evaluate


async def run_monitor(s, r):
    d = json.loads(r.data)
    start = time.monotonic()
    error = None
    status = None
    try:
        async with httpx.AsyncClient(
            trust_env=False, follow_redirects=False, timeout=d["timeout"]
        ) as client:
            async with client.stream(d["method"], d["url"]) as result:
                status = result.status_code
    except httpx.TimeoutException:
        error = "timeout"
    except httpx.HTTPError:
        error = "connection_error"
    ok = status == d["expected_status"]
    if not ok and error is None:
        error = "unexpected_status"
    observation = {
        "monitor_id": r.id,
        "asset_id": d["asset_id"],
        "ok": ok,
        "status_code": status,
        "error": error,
        "response_ms": round((time.monotonic() - start) * 1000, 2),
    }
    add(s, r.org_id, "checks", observation)
    d["last_run"] = time.time()
    r.data = json.dumps(d)
    evaluate(
        s,
        r.org_id,
        d["asset_id"],
        {
            "service_unavailable": 0 if ok else 1,
            "_monitor_id": r.id,
            "_continuity_seconds": max(45, d["interval"] * 2),
        },
    )
    return observation
