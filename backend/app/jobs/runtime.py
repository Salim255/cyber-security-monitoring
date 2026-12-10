"""SQLite-leased local scheduling, email queue processing and retention."""

import asyncio, json, time, os, html, logging
from email.message import EmailMessage
from sqlalchemy import select, delete, func
from ..core.database import Session, WorkerLease, Record, Agent, Metric, Batch, DATA
from ..services.alerts import evaluate
from ..services.monitoring import run_monitor


async def worker(owner):
    while True:
        try:
            with Session() as s:
                # BEGIN IMMEDIATE serializes lease acquisition across local processes.
                from sqlalchemy import text

                s.execute(text("BEGIN IMMEDIATE"))
                lease = s.get(WorkerLease, "scheduler")
                if lease and lease.expires > time.time() and lease.owner != owner:
                    s.rollback()
                    await asyncio.sleep(2)
                    continue
                if not lease:
                    lease = WorkerLease(
                        id="scheduler", owner=owner, expires=time.time() + 120
                    )
                    s.add(lease)
                else:
                    lease.owner = owner
                    lease.expires = time.time() + 120
                s.commit()
                for r in s.scalars(
                    select(Record).where(Record.kind == "monitors")
                ).all():
                    lease.expires = time.time() + 120
                    s.commit()
                    d = json.loads(r.data)
                    if (
                        d["enabled"]
                        and time.time() - d.get("last_run", 0) >= d["interval"]
                    ):
                        await run_monitor(s, r)
                for a in s.scalars(select(Agent).where(Agent.revoked == 0)).all():
                    evaluate(
                        s,
                        a.org_id,
                        a.asset_id,
                        {"agent_timeout": time.time() - a.heartbeat},
                    )
                for r in s.scalars(
                    select(Record)
                    .where(
                        Record.kind == "deliveries",
                        func.json_extract(Record.data, "$.status").in_(
                            ["queued", "retry", "processing"]
                        ),
                        func.json_extract(Record.data, "$.next_attempt") <= time.time(),
                    )
                    .order_by(Record.id)
                    .limit(100)
                ).all():
                    lease.expires = time.time() + 120
                    s.commit()
                    d = json.loads(r.data)
                    if (
                        d["status"] not in ["queued", "retry", "processing"]
                        or d["next_attempt"] > time.time()
                    ):
                        continue
                    d["status"] = "processing"
                    d["claimed_at"] = time.time()
                    r.data = json.dumps(d)
                    s.commit()
                    msg = EmailMessage()
                    msg["From"] = "sentinel@localhost"
                    msg["To"] = d["recipient"]
                    msg["Subject"] = d["subject"]
                    msg["X-Sentinel-Delivery-ID"] = str(r.id)
                    msg["Message-ID"] = (
                        "<" + d.get("message_key", str(r.id)) + "@sentinel.local>"
                    )
                    msg.set_content(d["body"])
                    msg.add_alternative(
                        "<html><body><h1>"
                        + html.escape(d["subject"])
                        + "</h1><p>"
                        + html.escape(d["body"]).replace("\n", "<br>")
                        + "</p></body></html>",
                        subtype="html",
                    )
                    try:
                        from ..services.mail import deliver

                        d["status"] = await asyncio.to_thread(deliver, msg, r.id)
                        d["attempts"].append(
                            {"time": time.time(), "result": d["status"]}
                        )
                    except (OSError, ValueError):
                        d["attempts"].append(
                            {"time": time.time(), "result": "storage_error"}
                        )
                        d["status"] = "failed" if len(d["attempts"]) >= 5 else "retry"
                        d["next_attempt"] = time.time() + min(
                            3600, 2 ** len(d["attempts"]) * 5
                        )
                    r.data = json.dumps(d)
                cutoff = (
                    time.time() - int(os.getenv("METRIC_RETENTION_DAYS", "7")) * 86400
                )
                s.execute(delete(Metric).where(Metric.timestamp < cutoff))
                s.execute(delete(Batch).where(Batch.created < cutoff))
                s.commit()
        except asyncio.CancelledError:
            with Session() as cleanup:
                cleanup.execute(
                    delete(WorkerLease).where(
                        WorkerLease.id == "scheduler", WorkerLease.owner == owner
                    )
                )
                cleanup.commit()
            raise
        except Exception:
            logging.exception("Background cycle failed")
        await asyncio.sleep(2)
