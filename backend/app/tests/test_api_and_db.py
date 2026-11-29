"""Integration tests for FastAPI endpoints, database persistence, inference, simulation, and alerts."""

from __future__ import annotations

import time
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.app.database.models import NetworkFlow, Prediction, SecurityAlert
from backend.app.database.session import init_db, session_scope
from backend.app.main import app
from backend.app.services.alert_engine import AlertEngine


@pytest.fixture(scope="module")
def client():
    init_db()
    with TestClient(app) as c:
        yield c


def test_health_and_core_endpoints(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["app"] == "SENTINEL AI"
    assert data["database_connected"] is True
    assert data["model_loaded"] is True

    r_dash = client.get("/api/dashboard/overview")
    assert r_dash.status_code == 200
    assert "kpis" in r_dash.json()

    r_ds = client.get("/api/datasets")
    assert r_ds.status_code == 200
    assert len(r_ds.json()["datasets"]) >= 3

    r_perf = client.get("/api/model/performance")
    assert r_perf.status_code == 200
    assert r_perf.json()["model_loaded"] is True
    assert r_perf.json()["selected_model_name"] in {"XGBoost", "Random Forest", "Decision Tree", "Logistic Regression"}

    r_comp = client.get("/api/model/comparison")
    assert r_comp.status_code == 200
    assert len(r_comp.json()["models"]) == 4

    r_mitre = client.get("/api/intelligence/mitre")
    assert r_mitre.status_code == 200
    assert r_mitre.json()["count"] >= 5

    r_capec = client.get("/api/intelligence/capec")
    assert r_capec.status_code == 200
    assert r_capec.json()["count"] >= 5

    r_prog = client.get("/api/progression")
    assert r_prog.status_code == 200


def test_single_flow_prediction_and_history_persistence(client: TestClient):
    sample_csv = Path("data/sample/cicids2017_authentic_replay.csv")
    assert sample_csv.exists()
    df = pd.read_csv(sample_csv, nrows=5)
    row = df.iloc[0].to_dict()
    features = {
        k: v
        for k, v in row.items()
        if k not in ("Flow ID", "Source IP", "Destination IP", "Timestamp", "Label", "_source_file")
    }

    r_pred = client.post(
        "/api/predict",
        json={
            "flow_id": "API-TEST-FLOW-1",
            "source_ip": str(row.get("Source IP", "192.168.10.50")),
            "destination_ip": str(row.get("Destination IP", "192.168.10.5")),
            "destination_port": int(row.get("Destination Port", 80)),
            "protocol": str(row.get("Protocol", "6")),
            "timestamp": str(row.get("Timestamp", "")),
            "features": features,
        },
    )
    assert r_pred.status_code == 200
    body = r_pred.json()
    assert body["flow_id"] == "API-TEST-FLOW-1"
    assert 0.0 <= body["confidence"] <= 1.0
    assert body["severity"] in {"INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"}

    r_hist = client.get("/api/predictions/history?limit=10")
    assert r_hist.status_code == 200
    assert any(item["flow_id"] == "API-TEST-FLOW-1" for item in r_hist.json()["items"])


def test_simulation_lifecycle_controls(client: TestClient):
    r_start = client.post(
        "/api/simulation/start",
        json={"playback_speed": 10.0, "max_events": 25},
    )
    assert r_start.status_code == 200
    assert r_start.json()["data_mode"] == "SIMULATED_DATA_REPLAY"
    assert r_start.json()["state"] == "RUNNING"

    time.sleep(0.4)
    r_pause = client.post("/api/simulation/pause")
    assert r_pause.status_code == 200
    assert r_pause.json()["state"] in {"PAUSED", "COMPLETED"}

    r_resume = client.post("/api/simulation/resume")
    assert r_resume.status_code == 200

    r_stop = client.post("/api/simulation/stop")
    assert r_stop.status_code == 200
    assert r_stop.json()["state"] in {"STOPPED", "COMPLETED"}

    r_reset = client.post("/api/simulation/reset")
    assert r_reset.status_code == 200
    assert r_reset.json()["state"] == "STOPPED"


def test_alert_engine_deduplication_and_status_update(client: TestClient):
    engine = AlertEngine(cooldown_seconds=60)
    with session_scope() as db:
        a1 = engine.maybe_create_alert(
            db,
            flow_id="TEST-F1",
            prediction="PortScan",
            confidence=0.92,
            severity="MEDIUM",
            source_ip="10.99.99.1",
            destination_ip="10.99.99.50",
            destination_port=22,
            protocol="6",
        )
        assert a1 is not None
        alert_id = a1.alert_id

        # Duplicate within cooldown should be suppressed
        a2 = engine.maybe_create_alert(
            db,
            flow_id="TEST-F2",
            prediction="PortScan",
            confidence=0.93,
            severity="MEDIUM",
            source_ip="10.99.99.1",
            destination_ip="10.99.99.50",
        )
        assert a2 is None

    r_list = client.get("/api/alerts?search=10.99.99.1")
    assert r_list.status_code == 200
    assert r_list.json()["total"] >= 1

    r_patch = client.patch(f"/api/alerts/{alert_id}", json={"status": "INVESTIGATING", "notes": "Triaged in test"})
    assert r_patch.status_code == 200
    assert r_patch.json()["status"] == "INVESTIGATING"

    r_csv = client.get("/api/alerts/export?search=10.99.99.1")
    assert r_csv.status_code == 200
    assert alert_id in r_csv.text

    # Clean up synthetic test records so DB retains real replay/prediction telemetry
    with session_scope() as db:
        for obj in db.query(SecurityAlert).filter_by(alert_id=alert_id).all():
            db.delete(obj)
        for obj in db.query(Prediction).filter_by(flow_id="API-TEST-FLOW-1").all():
            db.delete(obj)
        for obj in db.query(NetworkFlow).filter_by(flow_id="API-TEST-FLOW-1").all():
            db.delete(obj)
