from agent.collectors.system import Collector


def test_real_measurements_and_counter_reset(monkeypatch):
    c = Collector()
    sample, errors = c.collect()
    assert sample["timestamp"] > 0
    assert 0 <= sample["values"]["memory_percent"] <= 100
    assert sample["values"]["memory_total"] > 0
    assert sample["values"]["network_received_bps"] is None
    c.previous = (0, 10**30, 10**30)
    sample, _ = c.collect()
    assert sample["values"]["network_sent_bps"] is None


def test_permission_errors_are_reported(monkeypatch):
    import psutil

    c = Collector()

    def denied():
        raise PermissionError("denied")

    monkeypatch.setattr(psutil, "net_io_counters", denied)
    sample, errors = c.collect()
    assert any(e["collector"] == "network" for e in errors)
    assert "bytes_sent" not in sample["values"]
