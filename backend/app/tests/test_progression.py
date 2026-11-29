"""Controlled sequence tests for the Temporal Attack Progression Detection Engine."""

from __future__ import annotations

from backend.app.services.progression_engine import AttackProgressionEngine, SecurityEventRecord


def test_normal_traffic_produces_no_progression_cases():
    engine = AttackProgressionEngine(window_seconds=300)
    events = [
        SecurityEventRecord("E1", "F1", "BENIGN", 0.99, "2026-11-26T10:00:00", "10.0.0.2", "10.0.0.10"),
        SecurityEventRecord("E2", "F2", "BENIGN", 0.98, "2026-11-26T10:00:10", "10.0.0.2", "10.0.0.10"),
    ]
    assert engine.analyze_events(events) == []


def test_isolated_suspicious_event():
    engine = AttackProgressionEngine(window_seconds=300)
    events = [
        SecurityEventRecord("E1", "F1", "PortScan", 0.91, "2026-11-26T10:00:00", "192.168.10.50", "192.168.10.5"),
    ]
    cases = engine.analyze_events(events)
    assert len(cases) == 1
    assert cases[0]["status"] == "SUSPICIOUS"
    assert cases[0]["event_count"] == 1
    assert cases[0]["evidence"]


def test_repeated_suspicious_events():
    engine = AttackProgressionEngine(window_seconds=300)
    events = [
        SecurityEventRecord(f"E{i}", f"F{i}", "SSH-Patator", 0.94, f"2026-11-26T10:00:0{i}", "192.168.10.50", "192.168.10.5")
        for i in range(6)
    ]
    cases = engine.analyze_events(events)
    assert len(cases) == 1
    assert cases[0]["status"] == "POTENTIAL_PROGRESSION"
    assert cases[0]["event_count"] == 6


def test_related_multistage_events_high_risk():
    engine = AttackProgressionEngine(window_seconds=300)
    events = [
        SecurityEventRecord("E1", "F1", "PortScan", 0.95, "2026-11-26T10:00:00", "172.16.0.1", "192.168.10.50", destination_port=22),
        SecurityEventRecord("E2", "F2", "SSH-Patator", 0.92, "2026-11-26T10:00:30", "172.16.0.1", "192.168.10.50", destination_port=22),
        SecurityEventRecord("E3", "F3", "Infiltration", 0.89, "2026-11-26T10:01:10", "172.16.0.1", "192.168.10.50", destination_port=444),
        SecurityEventRecord("E4", "F4", "Bot", 0.90, "2026-11-26T10:01:45", "172.16.0.1", "192.168.10.50", destination_port=8080),
    ]
    cases = engine.analyze_events(events)
    assert len(cases) == 1
    assert cases[0]["status"] == "HIGH_RISK_PROGRESSION"
    assert len(cases[0]["matched_transitions"]) >= 2
    assert cases[0]["window_span_seconds"] == 105.0


def test_unrelated_endpoints_remain_separate():
    engine = AttackProgressionEngine(window_seconds=300)
    events = [
        SecurityEventRecord("E1", "F1", "PortScan", 0.92, "2026-11-26T10:00:00", "10.0.0.1", "10.0.0.99"),
        SecurityEventRecord("E2", "F2", "DDoS", 0.96, "2026-11-26T10:00:20", "10.0.0.2", "10.0.0.88"),
    ]
    cases = engine.analyze_events(events)
    assert len(cases) == 2
    assert all(c["status"] == "SUSPICIOUS" for c in cases)


def test_missing_timestamps_handled_safely():
    engine = AttackProgressionEngine(window_seconds=300)
    events = [
        SecurityEventRecord("E1", "F1", "PortScan", 0.91, None, "172.16.0.1", "192.168.10.50"),
        SecurityEventRecord("E2", "F2", "Web Attack - XSS", 0.88, "", "172.16.0.1", "192.168.10.50"),
    ]
    cases = engine.analyze_events(events)
    assert len(cases) == 1
    assert any("lacked valid timestamps" in ev for ev in cases[0]["evidence"])


def test_missing_source_ip_handled_safely():
    engine = AttackProgressionEngine(window_seconds=300)
    events = [
        SecurityEventRecord("E1", "F1", "PortScan", 0.90, "2026-11-26T10:00:00", None, "192.168.10.50"),
        SecurityEventRecord("E2", "F2", "DDoS", 0.95, "2026-11-26T10:00:15", None, "192.168.10.50"),
    ]
    cases = engine.analyze_events(events)
    assert len(cases) == 1
    assert cases[0]["correlation_type"] == "DESTINATION_ENDPOINT_ONLY"
