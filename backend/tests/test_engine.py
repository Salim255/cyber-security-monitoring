import json, time
from backend.app.core.database import Session, Organization
from backend.app.infrastructure.repositories.records import add, records
from backend.app.services.alerts import evaluate


def test_duration_deduplication_and_recovery(monkeypatch):
    with Session() as s:
        org = Organization(name="Isolated deterministic engine test")
        s.add(org)
        s.flush()
        asset = add(s, org.id, "assets", {"name": "Fixture asset"})
        add(
            s,
            org.id,
            "alert-policies",
            {
                "name": "Duration rule",
                "asset_id": asset.id,
                "metric": "cpu_percent",
                "threshold": 80,
                "operator": ">",
                "duration": 10,
                "severity": "warning",
                "enabled": True,
            },
        )
        clock = [1000.0]
        monkeypatch.setattr("backend.app.services.alerts.time.time", lambda: clock[0])
        evaluate(s, org.id, asset.id, {"cpu_percent": 90})
        assert not records(s, org.id, "alerts")
        clock[0] = 1005
        evaluate(s, org.id, asset.id, {"cpu_percent": None})
        assert not records(s, org.id, "alerts")
        clock[0] = 1011
        evaluate(s, org.id, asset.id, {"cpu_percent": 90})
        assert len(records(s, org.id, "alerts")) == 1
        clock[0] = 1012
        evaluate(s, org.id, asset.id, {"cpu_percent": 90})
        assert json.loads(records(s, org.id, "alerts")[0].data)["occurrences"] == 2
        clock[0] = 1013
        evaluate(s, org.id, asset.id, {"cpu_percent": 20})
        assert json.loads(records(s, org.id, "alerts")[0].data)["status"] == "resolved"
        clock[0] = 1020
        evaluate(s, org.id, asset.id, {"cpu_percent": 90})
        clock[0] = 1080
        evaluate(s, org.id, asset.id, {"cpu_percent": 90})
        assert len(records(s, org.id, "alerts")) == 1
        s.rollback()
