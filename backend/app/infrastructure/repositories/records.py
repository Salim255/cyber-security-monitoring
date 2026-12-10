"""Organization-scoped typed record access."""

import json, time
from sqlalchemy import select, func
from fastapi import HTTPException
from ...core.database import Record


def encode(r):
    return {"id": r.id, "created": r.created, **json.loads(r.data)}


def add(s, org, kind, data):
    r = Record(org_id=org, kind=kind, data=json.dumps(data), created=time.time())
    s.add(r)
    s.flush()
    return r


def records(s, org, kind, limit=500, before_id=None, filters=None):
    query = select(Record).where(Record.org_id == org, Record.kind == kind)
    if before_id is not None:
        query = query.where(Record.id < before_id)
    for key, value in (filters or {}).items():
        query = query.where(func.json_extract(Record.data, "$." + key) == value)
    return s.scalars(query.order_by(Record.id.desc()).limit(limit)).all()


def get(s, m, kind, id):
    r = s.get(Record, id)
    if not r or r.org_id != m.org_id or r.kind != kind:
        raise HTTPException(404, "Record not found")
    return r


def audit(s, org, event, actor):
    add(s, org, "events", {"event": event, "actor": actor})
