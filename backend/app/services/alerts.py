"""Deterministic alert state transitions and persistent notification creation."""

import json, time, secrets
from sqlalchemy import select, func
from ..core.database import Record
from ..infrastructure.repositories.records import add, records, encode


def queue(s, org, alert, event):
    for p in records(s, org, "notification-policies"):
        d = json.loads(p.data)
        if not d["enabled"] or alert["severity"] not in d["severities"]:
            continue
        recipient = s.get(Record, d["recipient_id"])
        if recipient and recipient.org_id == org:
            template = (
                s.get(Record, d.get("template_id")) if d.get("template_id") else None
            )
            text = (
                json.loads(template.data)["text"]
                if template and template.org_id == org
                else "{name} · {event}\nSeverity: {severity}\nInspect your local Sentinel console."
            )
            for key, value in {
                "name": alert["name"],
                "event": event,
                "severity": alert["severity"],
            }.items():
                text = text.replace("{" + key + "}", str(value))
            add(
                s,
                org,
                "deliveries",
                {
                    "body": text,
                    "message_key": secrets.token_hex(16),
                    "alert_id": alert["id"],
                    "event": event,
                    "recipient": json.loads(recipient.data)["email"],
                    "subject": f"[{alert['severity']}] {alert['name']} · {event}",
                    "status": "queued",
                    "attempts": [],
                    "next_attempt": 0,
                },
            )


def evaluate(s, org, asset, values):
    now = time.time()
    for r in records(s, org, "alert-policies"):
        p = json.loads(r.data)
        if not p["enabled"] or p["asset_id"] != asset or p["metric"] not in values:
            continue
        if p["metric"] == "service_unavailable" and p.get("monitor_id") != values.get(
            "_monitor_id"
        ):
            continue
        value = values[p["metric"]]
        if value is None:
            continue
        breach = {
            ">": value > p["threshold"],
            ">=": value >= p["threshold"],
            "<": value < p["threshold"],
            "<=": value <= p["threshold"],
        }[p["operator"]]
        active = s.scalar(
            select(Record)
            .where(
                Record.org_id == org,
                Record.kind == "alerts",
                func.json_extract(Record.data, "$.rule_id") == r.id,
                func.json_extract(Record.data, "$.status") != "resolved",
            )
            .limit(1)
        )
        if breach:
            if now - p.get("last_evaluation", now) > values.get(
                "_continuity_seconds", 45
            ):
                p["breach_since"] = None
            p["breach_since"] = p.get("breach_since") or now
            if now - p["breach_since"] >= p["duration"]:
                if active:
                    d = json.loads(active.data)
                    d["occurrences"] += 1
                    d["last_seen"] = now
                    active.data = json.dumps(d)
                    add(
                        s,
                        org,
                        "alert-occurrences",
                        {"alert_id": active.id, "value": value, "time": now},
                    )
                else:
                    a = add(
                        s,
                        org,
                        "alerts",
                        {
                            "rule_id": r.id,
                            "asset_id": asset,
                            "name": p["name"],
                            "severity": p["severity"],
                            "status": "open",
                            "value": value,
                            "occurrences": 1,
                            "last_seen": now,
                            "timeline": [{"event": "opened", "time": now}],
                        },
                    )
                    add(
                        s,
                        org,
                        "alert-occurrences",
                        {"alert_id": a.id, "value": value, "time": now},
                    )
                    queue(s, org, encode(a), "opened")
        else:
            p["breach_since"] = None
            if active:
                d = json.loads(active.data)
                d["status"] = "resolved"
                d["timeline"].append({"event": "recovered", "time": now})
                active.data = json.dumps(d)
                queue(s, org, encode(active), "recovered")
        p["last_evaluation"] = now
        r.data = json.dumps(p)
