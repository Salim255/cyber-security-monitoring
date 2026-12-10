import os, tempfile, time, json, asyncio
from pathlib import Path

from fastapi.testclient import TestClient
from backend.app.core.database import (
    Base,
    engine,
    Session,
    User,
    LoginSession,
    Membership,
    Record,
    Metric,
)
from backend.app.main import app

Base.metadata.create_all(engine)


def account(client, email="owner@example.test"):
    body = {"email": email, "password": "a-long-test-password", "name": "Operator"}
    assert client.post("/api/v1/auth/register", json=body).status_code == 201
    response = client.post("/api/v1/auth/login", json=body)
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["token"]}


def setup(client):
    h = account(client)
    org = client.post(
        "/api/v1/organizations", headers=h, json={"name": "Test workspace"}
    ).json()
    h["X-Organization-Id"] = str(org["id"])
    a = client.post(
        "/api/v1/assets",
        headers=h,
        json={
            "name": "Authorized test machine",
            "authorization": "Test-only enrollment",
        },
    )
    assert a.status_code == 201
    return h, a.json()["id"]


def test_full_persisted_alert_outbox_recovery():
    with TestClient(app) as c:
        h, asset = setup(c)
        assert c.get("/api/v1/dashboard/summary", headers=h).json()["assets"] == 1
        rec = c.post(
            "/api/v1/notifications/recipients",
            headers=h,
            json={"email": "ops@example.test", "authorized": True},
        ).json()
        assert (
            c.post(
                "/api/v1/notifications/policies",
                headers=h,
                json={
                    "name": "Warnings",
                    "recipient_id": rec["id"],
                    "severities": ["warning"],
                },
            ).status_code
            == 201
        )
        assert (
            c.post(
                "/api/v1/alert-policies",
                headers=h,
                json={
                    "name": "CPU observation",
                    "asset_id": asset,
                    "metric": "cpu_percent",
                    "threshold": 10,
                },
            ).status_code
            == 201
        )
        enrollment = c.post(
            "/api/v1/agents/register", headers=h, json={"asset_id": asset}
        ).json()
        ah = {"Authorization": "Bearer " + enrollment["token"]}
        payload = {
            "batch_id": "batch-1",
            "samples": [
                {
                    "timestamp": time.time(),
                    "values": {"cpu_percent": 20, "memory_percent": 30},
                }
            ],
        }
        assert (
            c.post("/api/v1/ingestion/metrics", headers=ah, json=payload).json()[
                "accepted"
            ]
            == 1
        )
        assert c.post("/api/v1/ingestion/metrics", headers=ah, json=payload).json()[
            "duplicate"
        ]
        alerts = c.get("/api/v1/alerts", headers=h).json()
        assert len(alerts) == 1
        id = alerts[0]["id"]
        assert (
            c.post(f"/api/v1/alerts/{id}/acknowledge", headers=h).json()["status"]
            == "acknowledged"
        )
        payload["batch_id"] = "batch-2"
        assert (
            c.post("/api/v1/ingestion/metrics", headers=ah, json=payload).status_code
            == 200
        )
        assert len(c.get("/api/v1/alerts", headers=h).json()) == 1
        payload["batch_id"] = "recovery"
        payload["samples"][0]["values"]["cpu_percent"] = 0
        c.post("/api/v1/ingestion/metrics", headers=ah, json=payload)
        assert c.get(f"/api/v1/alerts/{id}", headers=h).json()["status"] == "resolved"
        deadline = time.time() + 5
        while time.time() < deadline:
            deliveries = c.get("/api/v1/notifications/deliveries", headers=h).json()
            if len(deliveries) == 2 and all(
                r["status"] == "stored_locally" for r in deliveries
            ):
                break
            time.sleep(0.1)
        assert len(deliveries) == 2
        assert all(r["status"] == "stored_locally" for r in deliveries)
        message = c.get(
            "/api/v1/notifications/local-inbox/" + str(deliveries[0]["id"]), headers=h
        ).json()["mime"]
        assert "multipart/alternative" in message and "text/html" in message
        assert (
            len(c.get(f"/api/v1/metrics/series?asset_id={asset}", headers=h).json())
            == 3
        )
        assert (
            c.get(f"/api/v1/metrics/summary?asset_id={asset}", headers=h).json()[
                "cpu_percent"
            ]["count"]
            == 3
        )
        assert (
            c.post(f"/api/v1/agents/{enrollment['id']}/revoke", headers=h).status_code
            == 200
        )
        assert (
            c.post("/api/v1/ingestion/metrics", headers=ah, json=payload).status_code
            == 401
        )
    with TestClient(app) as restarted:
        assert (
            restarted.get("/api/v1/alerts", headers=h).json()[0]["status"] == "resolved"
        )
        assert (
            len(restarted.get("/api/v1/notifications/deliveries", headers=h).json())
            == 2
        )


def test_identity_isolation_and_permissions():
    with TestClient(app) as c:
        h = account(c, "second@example.test")
        assert (
            c.post(
                "/api/v1/auth/register",
                json={
                    "email": "second@example.test",
                    "password": "a-long-test-password",
                },
            ).status_code
            == 409
        )
        assert (
            c.post(
                "/api/v1/auth/login",
                json={
                    "email": "second@example.test",
                    "password": "incorrect-long-password",
                },
            ).status_code
            == 401
        )
        assert c.get("/api/v1/assets").status_code == 401
        org = c.post(
            "/api/v1/organizations", headers=h, json={"name": "Isolated"}
        ).json()
        h["X-Organization-Id"] = str(org["id"])
        with Session() as s:
            membership = s.query(Membership).filter_by(org_id=org["id"]).one()
            assert membership.role == "Owner"
            membership.role = "Viewer"
            s.commit()
            assert (
                s.query(User)
                .filter_by(email="second@example.test")
                .one()
                .password.startswith("$argon2")
            )
        assert (
            c.post(
                "/api/v1/assets",
                headers=h,
                json={"name": "Denied", "authorization": "Authorized test"},
            ).status_code
            == 403
        )
        h["X-Organization-Id"] = "1"
        assert c.get("/api/v1/assets", headers=h).status_code == 403
        assert c.post("/api/v1/auth/logout", headers=h).status_code == 200
        assert c.get("/api/v1/auth/me", headers=h).status_code == 401


def test_monitor_destination_validation_and_failure():
    with TestClient(app) as c:
        h = account(c, "monitor@example.test")
        o = c.post(
            "/api/v1/organizations", headers=h, json={"name": "Monitoring"}
        ).json()
        h["X-Organization-Id"] = str(o["id"])
        a = c.post(
            "/api/v1/assets",
            headers=h,
            json={
                "name": "Service",
                "authorization": "Explicit test service authorization",
            },
        ).json()["id"]
        body = {
            "name": "Local check",
            "asset_id": a,
            "url": "http://example.com:8080",
            "authorization": "Explicit authorization",
        }
        assert c.post("/api/v1/monitors", headers=h, json=body).status_code == 422
        body["url"] = "http://127.0.0.1:22"
        assert c.post("/api/v1/monitors", headers=h, json=body).status_code == 422
        body["url"] = "http://127.0.0.1:19999"
        body["enabled"] = False
        m = c.post("/api/v1/monitors", headers=h, json=body).json()
        result = c.post(f"/api/v1/monitors/{m['id']}/run", headers=h).json()
        assert result["ok"] is False
        assert result["error"] == "connection_error"
