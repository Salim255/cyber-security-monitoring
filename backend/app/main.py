import asyncio, hashlib, html, json, os, secrets, time, logging
from contextlib import asynccontextmanager
from email.message import EmailMessage
from typing import Optional, Literal
from urllib.parse import urlsplit
import httpx
from argon2 import PasswordHasher
from fastapi import FastAPI, Depends, Header, HTTPException, Request, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select, delete, func
from sqlalchemy.orm import Session as DBSession
from sqlalchemy.exc import IntegrityError
from .core.database import (
    Session,
    User,
    LoginSession,
    Organization,
    Membership,
    Record,
    Agent,
    Batch,
    Metric,
    DATA,
    WorkerLease,
    AuditEvent,
)

ph = PasswordHasher()
ROLES = [
    "Owner",
    "Administrator",
    "Security Analyst",
    "Infrastructure Operator",
    "Viewer",
]


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def db():
    with Session() as session:
        yield session


def user(authorization: str = Header(default=""), s: DBSession = Depends(db)):
    token = authorization.removeprefix("Bearer ")
    login = s.get(LoginSession, digest(token))
    if not login or login.expires < time.time():
        raise HTTPException(401, "Session required")
    return s.get(User, login.user_id)


def scope(
    x_organization_id: int = Header(...), u=Depends(user), s: DBSession = Depends(db)
):
    membership = s.scalar(
        select(Membership).where(
            Membership.org_id == x_organization_id, Membership.user_id == u.id
        )
    )
    if not membership:
        raise HTTPException(403, "Organization access denied")
    return membership


def write(m):
    if m.role not in ROLES[:4]:
        raise HTTPException(403, "Read-only membership")


def admin(m):
    if m.role not in ROLES[:2]:
        raise HTTPException(403, "Administrator required")


from .infrastructure.repositories.records import encode, add, records, get, audit

from .domain.contracts import (
    Strict,
    Credentials,
    LoginCredentials,
    Name,
    Asset,
    Enrollment,
    Sample,
    Ingestion,
    Monitor,
    Rule,
    Recipient,
    Policy,
)


def agent_auth(authorization: str = Header(default=""), s: DBSession = Depends(db)):
    a = s.scalar(
        select(Agent).where(
            Agent.secret == digest(authorization.removeprefix("Bearer ")),
            Agent.revoked == 0,
        )
    )
    if not a:
        raise HTTPException(401, "Agent credential required")
    return a


from .services.alerts import evaluate

from .services.monitoring import run_monitor

from .jobs.runtime import worker
from .services.bootstrap import bootstrap_admin


@asynccontextmanager
async def lifespan(app):
    if os.getenv("APP_MODE", "offline") != "offline":
        raise RuntimeError("Only offline application mode is supported")
    if os.getenv("EMAIL_TRANSPORT", "local_outbox") not in [
        "local_outbox",
        "local_smtp",
    ]:
        raise RuntimeError("Only local_outbox and local_smtp transports are supported")
    if not 1 <= int(os.getenv("METRIC_RETENTION_DAYS", "7")) <= 365:
        raise RuntimeError("METRIC_RETENTION_DAYS must be between 1 and 365")
    with Session() as check:
        check.execute(select(User.id).limit(1))
    bootstrap_admin()
    owner = secrets.token_hex(16)
    task = asyncio.create_task(worker(owner))
    app.state.worker = task
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    with Session() as s:
        s.execute(delete(WorkerLease).where(WorkerLease.owner == owner))
        s.commit()


app = FastAPI(title="Sentinel Local", version="0.1.0", lifespan=lifespan)


@app.middleware("http")
async def limits(request: Request, call_next):
    try:
        length = int(request.headers.get("content-length", "0"))
    except ValueError:
        return Response(status_code=400)
    if length > 262144:
        return Response(status_code=413)
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > 262144:
            return Response(status_code=413)
    request._body = bytes(body)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response


P = "/api/v1"


@app.get(P + "/health")
def health():
    return {
        "status": "ok",
        "mode": "offline",
        "email_transport": os.getenv("EMAIL_TRANSPORT", "local_outbox"),
    }


@app.get(P + "/health/database")
def health_db(s: DBSession = Depends(db)):
    s.execute(select(User.id).limit(1))
    return {"status": "ok"}


@app.get(P + "/health/workers")
def health_workers():
    return {"running": hasattr(app.state, "worker") and not app.state.worker.done()}


@app.post(P + "/auth/register", status_code=201)
def register(c: Credentials, s: DBSession = Depends(db)):
    email = c.email.lower()
    if s.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Email already registered")
    u = User(email=email, password=ph.hash(c.password), name=c.name)
    s.add(u)
    s.flush()
    s.add(AuditEvent(user_id=u.id, event="registered", created=time.time()))
    s.commit()
    return {"id": u.id, "email": email}


@app.post(P + "/auth/login")
def login(c: LoginCredentials, s: DBSession = Depends(db)):
    u = s.scalar(select(User).where(User.email == c.email.lower()))
    try:
        ph.verify(u.password if u else ph.hash("invalid-password"), c.password)
    except Exception:
        s.add(
            AuditEvent(
                user_id=u.id if u else None, event="login.failed", created=time.time()
            )
        )
        s.commit()
        raise HTTPException(401, "Invalid credentials")
    if not u:
        raise HTTPException(401, "Invalid credentials")
    s.add(AuditEvent(user_id=u.id, event="login.success", created=time.time()))
    token = secrets.token_urlsafe(32)
    s.add(LoginSession(id=digest(token), user_id=u.id, expires=time.time() + 28800))
    s.commit()
    return {"token": token, "expires_in": 28800}


@app.post(P + "/auth/logout")
def logout(
    authorization: str = Header(default=""), u=Depends(user), s: DBSession = Depends(db)
):
    s.add(AuditEvent(user_id=u.id, event="logout", created=time.time()))
    s.execute(
        delete(LoginSession).where(
            LoginSession.id == digest(authorization.removeprefix("Bearer "))
        )
    )
    s.commit()
    return {"ok": True}


@app.get(P + "/auth/me")
@app.get(P + "/users/me")
def me(u=Depends(user)):
    return {"id": u.id, "email": u.email, "name": u.name}


@app.get(P + "/organizations")
def organizations(u=Depends(user), s: DBSession = Depends(db)):
    return [
        {"id": o.id, "name": o.name, "role": m.role}
        for o, m in s.execute(
            select(Organization, Membership)
            .join(Membership, Membership.org_id == Organization.id)
            .where(Membership.user_id == u.id)
        )
    ]


@app.post(P + "/organizations", status_code=201)
def organization(c: Name, u=Depends(user), s: DBSession = Depends(db)):
    o = Organization(name=c.name)
    s.add(o)
    s.flush()
    s.add(Membership(org_id=o.id, user_id=u.id, role="Owner"))
    audit(s, o.id, "organization.created", u.id)
    s.commit()
    return {"id": o.id, "name": o.name}


@app.get(P + "/organizations/{id}/members")
def members(id: int, m=Depends(scope), s: DBSession = Depends(db)):
    if id != m.org_id:
        raise HTTPException(403)
    return [
        {"user_id": x.user_id, "role": x.role}
        for x in s.scalars(select(Membership).where(Membership.org_id == id))
    ]


@app.get(P + "/organizations/{id}/roles")
def roles(id: int, m=Depends(scope)):
    if id != m.org_id:
        raise HTTPException(403)
    return ROLES


@app.get(P + "/assets")
def assets(
    q: str = "",
    limit: int = Query(default=100, ge=1, le=500),
    before_id: Optional[int] = None,
    m=Depends(scope),
    s: DBSession = Depends(db),
):
    return [
        encode(r)
        for r in records(s, m.org_id, "assets", limit, before_id)
        if q.lower() in r.data.lower()
    ]


@app.post(P + "/assets", status_code=201)
def create_asset(c: Asset, m=Depends(scope), s: DBSession = Depends(db)):
    write(m)
    r = add(s, m.org_id, "assets", {**c.model_dump(), "status": "unknown"})
    audit(s, m.org_id, "asset.created", m.user_id)
    s.commit()
    return encode(r)


@app.get(P + "/assets/{id}")
def asset(id: int, m=Depends(scope), s: DBSession = Depends(db)):
    return encode(get(s, m, "assets", id))


@app.patch(P + "/assets/{id}")
def edit_asset(id: int, c: Asset, m=Depends(scope), s: DBSession = Depends(db)):
    write(m)
    r = get(s, m, "assets", id)
    r.data = json.dumps(
        {**c.model_dump(), "status": "archived" if c.archived else "unknown"}
    )
    s.commit()
    return encode(r)


@app.post(P + "/agents/register", status_code=201)
def enroll(c: Enrollment, m=Depends(scope), s: DBSession = Depends(db)):
    admin(m)
    if json.loads(get(s, m, "assets", c.asset_id).data).get("archived"):
        raise HTTPException(409, "Archived assets cannot enroll agents")
    token = secrets.token_urlsafe(32)
    a = Agent(org_id=m.org_id, asset_id=c.asset_id, secret=digest(token))
    s.add(a)
    s.commit()
    return {
        "id": a.id,
        "token": token,
        "warning": "Shown once. Store only in a local private credential file.",
    }


@app.get(P + "/agents")
def agents(m=Depends(scope), s: DBSession = Depends(db)):
    return [
        {
            "id": a.id,
            "asset_id": a.asset_id,
            "heartbeat": a.heartbeat,
            "revoked": bool(a.revoked),
            "online": not a.revoked and time.time() - a.heartbeat < 45,
        }
        for a in s.scalars(select(Agent).where(Agent.org_id == m.org_id))
    ]


@app.post(P + "/agents/{id}/revoke")
def revoke(id: int, m=Depends(scope), s: DBSession = Depends(db)):
    admin(m)
    a = s.get(Agent, id)
    if not a or a.org_id != m.org_id:
        raise HTTPException(404)
    a.revoked = 1
    s.commit()
    return {"ok": True}


@app.post(P + "/agents/{id}/heartbeat")
def heartbeat(id: int, a=Depends(agent_auth), s: DBSession = Depends(db)):
    if id != a.id:
        raise HTTPException(403)
    a.heartbeat = time.time()
    s.commit()
    return {"ok": True}


METRICS = {
    "cpu_percent",
    "memory_percent",
    "disk_percent",
    "memory_total",
    "memory_available",
    "memory_used",
    "swap_used",
    "disk_total",
    "disk_used",
    "disk_free",
    "disk_read_bytes",
    "disk_write_bytes",
    "bytes_sent",
    "bytes_received",
    "packets_sent",
    "packets_received",
    "network_sent_bps",
    "network_received_bps",
    "uptime",
    "boot_time",
    "logical_cpus",
    "physical_cpus",
    "cpu_frequency",
}


@app.post(P + "/ingestion/metrics")
def ingest(c: Ingestion, a=Depends(agent_auth), s: DBSession = Depends(db)):
    if s.scalar(
        select(Batch).where(Batch.agent_id == a.id, Batch.batch_id == c.batch_id)
    ):
        return {"duplicate": True}
    last_observed = (
        s.scalar(
            select(func.max(Metric.timestamp)).where(
                Metric.org_id == a.org_id, Metric.asset_id == a.asset_id
            )
        )
        or 0
    )
    for sample in sorted(c.samples, key=lambda x: x.timestamp):
        if not time.time() - 7 * 86400 <= sample.timestamp <= time.time() + 60:
            raise HTTPException(422, "Timestamp outside accepted range")
        if not set(sample.values) <= METRICS:
            raise HTTPException(422, "Unknown metric")
        import math

        if any(
            v is not None
            and (not math.isfinite(v) or v < 0 or (k.endswith("_percent") and v > 100))
            for k, v in sample.values.items()
        ):
            raise HTTPException(422, "Invalid metric value")
        s.add(
            Metric(
                org_id=a.org_id,
                asset_id=a.asset_id,
                timestamp=sample.timestamp,
                data=json.dumps(
                    {
                        **sample.values,
                        "observations": (
                            sample.observations.model_dump()
                            if sample.observations
                            else None
                        ),
                    }
                ),
            )
        )
        if time.time() - sample.timestamp < 30 and sample.timestamp >= last_observed:
            evaluate(s, a.org_id, a.asset_id, sample.values)
        last_observed = max(last_observed, sample.timestamp)
    s.add(Batch(agent_id=a.id, batch_id=c.batch_id, created=time.time()))
    a.heartbeat = time.time()
    try:
        s.commit()
    except IntegrityError:
        s.rollback()
        if s.scalar(
            select(Batch).where(Batch.agent_id == a.id, Batch.batch_id == c.batch_id)
        ):
            return {"duplicate": True}
        raise HTTPException(409, "Concurrent ingestion conflict; retry batch")
    return {"accepted": len(c.samples)}


@app.get(P + "/metrics/series")
@app.get(P + "/metrics/query")
def series(
    asset_id: int, hours: float = 1, m=Depends(scope), s: DBSession = Depends(db)
):
    get(s, m, "assets", asset_id)
    if hours <= 0 or hours > 168:
        raise HTTPException(422, "Range must be between zero and 168 hours")
    rows = s.scalars(
        select(Metric)
        .where(
            Metric.org_id == m.org_id,
            Metric.asset_id == asset_id,
            Metric.timestamp >= time.time() - hours * 3600,
        )
        .order_by(Metric.timestamp.desc())
        .limit(5000)
    ).all()
    return [{"timestamp": r.timestamp, **json.loads(r.data)} for r in reversed(rows)]


@app.get(P + "/metrics/latest")
def latest(asset_id: int, m=Depends(scope), s: DBSession = Depends(db)):
    get(s, m, "assets", asset_id)
    r = s.scalar(
        select(Metric)
        .where(Metric.org_id == m.org_id, Metric.asset_id == asset_id)
        .order_by(Metric.timestamp.desc())
        .limit(1)
    )
    return (
        {
            "timestamp": r.timestamp,
            "stale": time.time() - r.timestamp > 30,
            **json.loads(r.data),
        }
        if r
        else None
    )


@app.get(P + "/metrics/definitions")
def definitions(m=Depends(scope)):
    return sorted(METRICS)


@app.get(P + "/metrics/summary")
def summary(
    asset_id: int, hours: float = 1, m=Depends(scope), s: DBSession = Depends(db)
):
    rows = series(asset_id, hours, m, s)
    result = {}
    for k in METRICS:
        values = [r[k] for r in rows if r.get(k) is not None]
        if values:
            result[k] = {
                "min": min(values),
                "max": max(values),
                "average": sum(values) / len(values),
                "count": len(values),
            }
    return result


def validate_monitor(c, m, s):
    get(s, m, "assets", c.asset_id)
    try:
        url = urlsplit(c.url)
        port = url.port
    except ValueError:
        raise HTTPException(422, "Invalid URL")
    if (
        url.scheme != "http"
        or url.hostname not in ["127.0.0.1", "::1"]
        or url.username
        or url.password
        or url.fragment
    ):
        raise HTTPException(
            422,
            "Only explicitly authorized numeric loopback HTTP targets are supported",
        )
    if port is None or port < 1024:
        raise HTTPException(422, "An explicit unprivileged port is required")


@app.post(P + "/monitors", status_code=201)
def create_monitor(c: Monitor, m=Depends(scope), s: DBSession = Depends(db)):
    admin(m)
    validate_monitor(c, m, s)
    r = add(s, m.org_id, "monitors", c.model_dump())
    s.commit()
    return encode(r)


@app.post(P + "/monitors/{id}/run")
async def check(id: int, m=Depends(scope), s: DBSession = Depends(db)):
    write(m)
    r = get(s, m, "monitors", id)
    result = await run_monitor(s, r)
    s.commit()
    return result


@app.get(P + "/monitors/{id}/history")
def check_history(id: int, m=Depends(scope), s: DBSession = Depends(db)):
    get(s, m, "monitors", id)
    return [
        encode(r) for r in records(s, m.org_id, "checks", filters={"monitor_id": id})
    ]


@app.post(P + "/alert-policies", status_code=201)
def rule(c: Rule, m=Depends(scope), s: DBSession = Depends(db)):
    write(m)
    get(s, m, "assets", c.asset_id)
    if c.metric == "service_unavailable" and c.monitor_id is None:
        raise HTTPException(422, "Service rules require monitor_id")
    if c.monitor_id is not None:
        monitor = get(s, m, "monitors", c.monitor_id)
        if json.loads(monitor.data)["asset_id"] != c.asset_id:
            raise HTTPException(422, "Monitor asset mismatch")
    r = add(s, m.org_id, "alert-policies", c.model_dump())
    s.commit()
    return encode(r)


@app.post(P + "/alerts/{id}/{action}")
def transition(
    id: int,
    action: Literal["acknowledge", "resolve"],
    m=Depends(scope),
    s: DBSession = Depends(db),
):
    write(m)
    r = get(s, m, "alerts", id)
    d = json.loads(r.data)
    d["status"] = "acknowledged" if action == "acknowledge" else "resolved"
    d["timeline"].append(
        {"event": d["status"], "time": time.time(), "user_id": m.user_id}
    )
    r.data = json.dumps(d)
    s.commit()
    return encode(r)


@app.get(P + "/alerts/{id}/timeline")
def timeline(id: int, m=Depends(scope), s: DBSession = Depends(db)):
    return json.loads(get(s, m, "alerts", id).data)["timeline"]


@app.post(P + "/notifications/recipients", status_code=201)
def recipient(c: Recipient, m=Depends(scope), s: DBSession = Depends(db)):
    admin(m)
    r = add(s, m.org_id, "recipients", c.model_dump())
    s.commit()
    return encode(r)


@app.post(P + "/notifications/policies", status_code=201)
def notification_policy(c: Policy, m=Depends(scope), s: DBSession = Depends(db)):
    admin(m)
    get(s, m, "recipients", c.recipient_id)
    if c.template_id is not None:
        get(s, m, "templates", c.template_id)
    r = add(s, m.org_id, "notification-policies", c.model_dump())
    s.commit()
    return encode(r)


@app.get(P + "/notifications/local-inbox/{id}")
def inbox(id: int, m=Depends(scope), s: DBSession = Depends(db)):
    r = get(s, m, "deliveries", id)
    path = DATA / "outbox" / f"{r.id}.eml"
    if not path.exists():
        raise HTTPException(404, "Message not generated")
    received = None
    from email.parser import BytesParser
    from email import policy as email_policy

    for candidate in list((DATA / "smtp-inbox").glob("*.eml"))[-1000:]:
        message = BytesParser(policy=email_policy.default).parsebytes(
            candidate.read_bytes()
        )
        if (
            message.get("X-Sentinel-Delivery-ID") == str(id)
            and message.get("To") == json.loads(r.data)["recipient"]
        ):
            received = candidate.read_text()
            break
    return {
        "delivery": encode(r),
        "mime": path.read_text(),
        "received_by_local_test_inbox": received is not None,
        "received_mime": received,
    }


@app.post(P + "/notifications/deliveries/{id}/retry")
def retry(id: int, m=Depends(scope), s: DBSession = Depends(db)):
    admin(m)
    r = get(s, m, "deliveries", id)
    d = json.loads(r.data)
    if d["status"] not in ["failed", "retry"]:
        raise HTTPException(409, "Delivery is not failed")
    d["status"] = "queued"
    d["next_attempt"] = 0
    r.data = json.dumps(d)
    s.commit()
    return encode(r)


@app.get(P + "/dashboard/summary")
def dashboard(m=Depends(scope), s: DBSession = Depends(db)):
    assets = records(s, m.org_id, "assets")
    aa = agents(m, s)
    alerts = [encode(r) for r in records(s, m.org_id, "alerts")]
    return {
        "assets": len(assets),
        "active_agents": sum(a["online"] for a in aa),
        "active_alerts": sum(a["status"] != "resolved" for a in alerts),
        "notifications": len(records(s, m.org_id, "deliveries")),
        "online_assets": sum(
            asset_health(a.id, m, s)["status"] == "online" for a in assets
        ),
        "offline_assets": sum(
            asset_health(a.id, m, s)["status"] == "offline" for a in assets
        ),
        "mode": "offline",
    }


# Explicit route registration keeps all generic reads scoped and bounded.
def list_route(kind):
    def endpoint(
        limit: int = Query(default=100, ge=1, le=500),
        before_id: Optional[int] = None,
        severity: Optional[str] = None,
        status: Optional[str] = None,
        asset_id: Optional[int] = None,
        m=Depends(scope),
        s: DBSession = Depends(db),
    ):
        filters = {}
        if kind == "alerts":
            if severity:
                filters["severity"] = severity
            if status:
                filters["status"] = status
            if asset_id is not None:
                filters["asset_id"] = asset_id
        return [
            encode(r) for r in records(s, m.org_id, kind, limit, before_id, filters)
        ]

    return endpoint


def detail_route(kind):
    def endpoint(id: int, m=Depends(scope), s: DBSession = Depends(db)):
        return encode(get(s, m, kind, id))

    return endpoint


for path, kind in [
    ("monitors", "monitors"),
    ("alert-policies", "alert-policies"),
    ("alerts", "alerts"),
    ("notifications/recipients", "recipients"),
    ("notifications/policies", "notification-policies"),
    ("notifications/queue", "deliveries"),
    ("notifications/deliveries", "deliveries"),
    ("notifications/local-inbox", "deliveries"),
    ("dashboard/recent-events", "events"),
]:
    app.add_api_route(P + "/" + path, list_route(kind), methods=["GET"])
    app.add_api_route(P + "/" + path + "/{id}", detail_route(kind), methods=["GET"])

from .services.preferences import Profile, Preferences


@app.patch(P + "/users/me")
def update_profile(c: Profile, u=Depends(user), s: DBSession = Depends(db)):
    u.name = c.name
    s.commit()
    return {"id": u.id, "name": u.name, "email": u.email}


@app.get(P + "/users/me/preferences")
def preferences(u=Depends(user)):
    return json.loads(u.preferences)


@app.patch(P + "/users/me/preferences")
def update_preferences(c: Preferences, u=Depends(user), s: DBSession = Depends(db)):
    u.preferences = json.dumps(c.model_dump())
    s.commit()
    return c


@app.get(P + "/organizations/{id}")
def organization_detail(id: int, m=Depends(scope), s: DBSession = Depends(db)):
    if id != m.org_id:
        raise HTTPException(403)
    o = s.get(Organization, id)
    return {"id": o.id, "name": o.name, "role": m.role}


@app.patch(P + "/organizations/{id}")
def organization_settings(
    id: int, c: Name, m=Depends(scope), s: DBSession = Depends(db)
):
    admin(m)
    if id != m.org_id:
        raise HTTPException(403)
    o = s.get(Organization, id)
    o.name = c.name
    audit(s, m.org_id, "organization.updated", m.user_id)
    s.commit()
    return {"id": o.id, "name": o.name}


class Member(Strict):
    email: str = Field(max_length=254)
    role: Literal[
        "Administrator", "Security Analyst", "Infrastructure Operator", "Viewer"
    ]


@app.post(P + "/organizations/{id}/members")
def add_member(id: int, c: Member, m=Depends(scope), s: DBSession = Depends(db)):
    admin(m)
    if id != m.org_id:
        raise HTTPException(403)
    u = s.scalar(select(User).where(User.email == c.email.lower()))
    if not u:
        raise HTTPException(404, "Register the local user first")
    if s.scalar(
        select(Membership).where(Membership.org_id == id, Membership.user_id == u.id)
    ):
        raise HTTPException(409, "Membership already exists")
    s.add(Membership(org_id=id, user_id=u.id, role=c.role))
    audit(s, id, "membership.created", m.user_id)
    s.commit()
    return {"user_id": u.id, "role": c.role}


@app.post(P + "/assets/{id}/archive")
def archive_asset(id: int, m=Depends(scope), s: DBSession = Depends(db)):
    write(m)
    r = get(s, m, "assets", id)
    d = json.loads(r.data)
    d["archived"] = True
    d["status"] = "archived"
    r.data = json.dumps(d)
    for a in s.scalars(
        select(Agent).where(Agent.asset_id == id, Agent.org_id == m.org_id)
    ):
        a.revoked = 1
    audit(s, m.org_id, "asset.archived", m.user_id)
    s.commit()
    return encode(r)


@app.get(P + "/assets/{id}/health")
def asset_health(id: int, m=Depends(scope), s: DBSession = Depends(db)):
    asset = get(s, m, "assets", id)
    if json.loads(asset.data).get("archived"):
        return {"status": "archived"}
    agents = s.scalars(
        select(Agent).where(
            Agent.asset_id == id, Agent.org_id == m.org_id, Agent.revoked == 0
        )
    ).all()
    observations = [a.heartbeat for a in agents if a.heartbeat]
    if not observations:
        return {"status": "unknown", "last_observation": None}
    recent = max(observations)
    return {
        "status": "online" if time.time() - recent < 45 else "offline",
        "last_observation": recent,
    }


@app.get(P + "/agents/{id}")
def agent_detail(id: int, m=Depends(scope), s: DBSession = Depends(db)):
    a = s.get(Agent, id)
    if not a or a.org_id != m.org_id:
        raise HTTPException(404)
    return {
        "id": a.id,
        "asset_id": a.asset_id,
        "heartbeat": a.heartbeat,
        "revoked": bool(a.revoked),
    }


@app.get(P + "/agents/{id}/configuration")
def agent_configuration(id: int, a=Depends(agent_auth)):
    if a.id != id:
        raise HTTPException(403)
    return {
        "interval": 5,
        "heartbeat_interval": 15,
        "retention_days": 7,
        "maximum_batch_samples": 120,
    }


@app.patch(P + "/monitors/{id}")
def update_monitor(id: int, c: Monitor, m=Depends(scope), s: DBSession = Depends(db)):
    admin(m)
    validate_monitor(c, m, s)
    r = get(s, m, "monitors", id)
    r.data = json.dumps(c.model_dump())
    s.commit()
    return encode(r)


@app.patch(P + "/alert-policies/{id}")
def update_rule(id: int, c: Rule, m=Depends(scope), s: DBSession = Depends(db)):
    write(m)
    get(s, m, "assets", c.asset_id)
    if c.metric == "service_unavailable":
        monitor = get(s, m, "monitors", c.monitor_id)
        if json.loads(monitor.data)["asset_id"] != c.asset_id:
            raise HTTPException(422, "Monitor asset mismatch")
    r = get(s, m, "alert-policies", id)
    r.data = json.dumps(c.model_dump())
    s.commit()
    return encode(r)


@app.get(P + "/alerts/{id}/occurrences")
def alert_occurrences(id: int, m=Depends(scope), s: DBSession = Depends(db)):
    d = encode(get(s, m, "alerts", id))
    return {
        "count": d["occurrences"],
        "last_seen": d["last_seen"],
        "observations": [
            encode(r)
            for r in records(s, m.org_id, "alert-occurrences", filters={"alert_id": id})
        ],
    }


class Template(Name):
    text: str = Field(min_length=1, max_length=4000)


@app.post(P + "/notifications/templates", status_code=201)
def create_template(c: Template, m=Depends(scope), s: DBSession = Depends(db)):
    admin(m)
    r = add(s, m.org_id, "templates", c.model_dump())
    s.commit()
    return encode(r)


app.add_api_route(
    P + "/notifications/templates", list_route("templates"), methods=["GET"]
)


@app.get(P + "/dashboard/infrastructure")
def infrastructure(m=Depends(scope), s: DBSession = Depends(db)):
    return [
        {**encode(r), "health": asset_health(r.id, m, s), "latest": latest(r.id, m, s)}
        for r in records(s, m.org_id, "assets")
    ]


# Optional compiled SPA, bundled locally. Unknown API paths never fall back to HTML.
from fastapi.responses import FileResponse
from .core.database import ROOT


@app.get("/{path:path}", include_in_schema=False)
def frontend(path: str):
    if path.startswith("api/"):
        raise HTTPException(404, "API endpoint not found")
    folder = (ROOT / "frontend/dist/sentinel/browser").resolve()
    target = (folder / path).resolve()
    if folder not in target.parents and target != folder:
        raise HTTPException(404)
    if target.is_file():
        return FileResponse(target)
    index = folder / "index.html"
    if not index.exists():
        raise HTTPException(
            404, "Build the Angular frontend or use its development server"
        )
    return FileResponse(index)
