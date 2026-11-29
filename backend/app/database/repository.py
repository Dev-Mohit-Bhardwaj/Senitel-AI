"""Database repository operations using parameterized SQLAlchemy queries."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from backend.app.database.models import (
    AttackEvent,
    ModelMetadataRecord,
    NetworkFlow,
    Prediction,
    ProgressionCase,
    SecurityAlert,
    SimulationSession,
)


def create_flow_and_prediction(
    db: Session,
    flow_data: Dict[str, Any],
    prediction_data: Dict[str, Any],
) -> Tuple[NetworkFlow, Prediction]:
    flow = NetworkFlow(
        flow_id=flow_data["flow_id"],
        source_ip=flow_data.get("source_ip"),
        destination_ip=flow_data.get("destination_ip"),
        source_port=flow_data.get("source_port"),
        destination_port=flow_data.get("destination_port"),
        protocol=flow_data.get("protocol"),
        flow_duration=flow_data.get("flow_duration"),
        total_fwd_packets=flow_data.get("total_fwd_packets"),
        total_bwd_packets=flow_data.get("total_bwd_packets"),
        traffic_source=flow_data.get("traffic_source", "API_SUBMISSION"),
        event_timestamp=flow_data.get("timestamp"),
        features_json=json.dumps(flow_data.get("features_summary", {})),
    )
    db.add(flow)
    db.flush()

    pred = Prediction(
        flow_db_id=flow.id,
        flow_id=flow.flow_id,
        predicted_label=prediction_data["prediction"],
        actual_label=prediction_data.get("actual_label"),
        confidence=float(prediction_data["confidence"]),
        severity=prediction_data["severity"],
        status=prediction_data["status"],
        model_version=prediction_data.get("model_version", "unknown"),
        confidence_warning=prediction_data.get("confidence_warning"),
        probabilities_json=json.dumps(prediction_data.get("class_probabilities", {})),
        traffic_source=flow.traffic_source,
        event_timestamp=flow.event_timestamp,
    )
    db.add(pred)
    db.flush()
    return flow, pred


def upsert_progression_case(db: Session, case_dict: Dict[str, Any]) -> ProgressionCase:
    existing = db.execute(
        select(ProgressionCase).where(ProgressionCase.case_id == case_dict["case_id"])
    ).scalar_one_or_none()
    payload = json.dumps(case_dict)
    if existing:
        existing.status = case_dict["status"]
        existing.risk_score = float(case_dict["risk_score"])
        existing.event_count = int(case_dict["event_count"])
        existing.mean_confidence = float(case_dict["mean_confidence"])
        existing.window_span_seconds = float(case_dict["window_span_seconds"])
        existing.first_seen = case_dict.get("first_seen")
        existing.last_seen = case_dict.get("last_seen")
        existing.payload_json = payload
        db.flush()
        return existing

    record = ProgressionCase(
        case_id=case_dict["case_id"],
        correlation_key=case_dict["correlation_key"],
        correlation_type=case_dict["correlation_type"],
        status=case_dict["status"],
        risk_score=float(case_dict["risk_score"]),
        event_count=int(case_dict["event_count"]),
        mean_confidence=float(case_dict["mean_confidence"]),
        window_span_seconds=float(case_dict["window_span_seconds"]),
        first_seen=case_dict.get("first_seen"),
        last_seen=case_dict.get("last_seen"),
        payload_json=payload,
    )
    db.add(record)
    db.flush()
    return record


def record_attack_event(db: Session, event_dict: Dict[str, Any]) -> AttackEvent:
    existing = db.execute(
        select(AttackEvent).where(AttackEvent.event_id == event_dict["event_id"])
    ).scalar_one_or_none()
    if existing:
        if event_dict.get("case_id"):
            existing.case_id = event_dict["case_id"]
        return existing
    ev = AttackEvent(
        event_id=event_dict["event_id"],
        flow_id=event_dict["flow_id"],
        attack_category=event_dict["attack_category"],
        attack_stage=event_dict["attack_stage"],
        confidence=float(event_dict["confidence"]),
        source_ip=event_dict.get("source_ip"),
        destination_ip=event_dict.get("destination_ip"),
        destination_port=event_dict.get("destination_port"),
        protocol=event_dict.get("protocol"),
        event_timestamp=event_dict.get("timestamp"),
        case_id=event_dict.get("case_id"),
    )
    db.add(ev)
    db.flush()
    return ev


def list_alerts_paginated(
    db: Session,
    page: int = 1,
    page_size: int = 20,
    severity: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
) -> Tuple[List[SecurityAlert], int]:
    stmt = select(SecurityAlert)
    count_stmt = select(func.count(SecurityAlert.id))

    filters = []
    if severity and severity.upper() != "ALL":
        filters.append(SecurityAlert.severity == severity.upper())
    if status and status.upper() != "ALL":
        filters.append(SecurityAlert.status == status.upper())
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(
            SecurityAlert.alert_id.ilike(pattern)
            | SecurityAlert.attack_category.ilike(pattern)
            | SecurityAlert.source_ip.ilike(pattern)
            | SecurityAlert.destination_ip.ilike(pattern)
            | SecurityAlert.flow_id.ilike(pattern)
        )
    if date_from:
        try:
            dt_from = datetime.fromisoformat(date_from)
            filters.append(SecurityAlert.created_at >= dt_from)
        except ValueError:
            pass
    if date_to:
        try:
            dt_to = datetime.fromisoformat(date_to)
            filters.append(SecurityAlert.created_at <= dt_to)
        except ValueError:
            pass

    for f in filters:
        stmt = stmt.where(f)
        count_stmt = count_stmt.where(f)

    sort_col_map = {
        "created_at": SecurityAlert.created_at,
        "severity": SecurityAlert.severity,
        "confidence": SecurityAlert.confidence,
        "attack_category": SecurityAlert.attack_category,
        "status": SecurityAlert.status,
    }
    col = sort_col_map.get(sort_by, SecurityAlert.created_at)
    stmt = stmt.order_by(desc(col) if sort_dir.lower() == "desc" else col)

    total = int(db.execute(count_stmt).scalar_one() or 0)
    offset = max(0, (page - 1) * page_size)
    items = list(db.execute(stmt.offset(offset).limit(page_size)).scalars().all())
    return items, total


def save_model_metadata_record(db: Session, metadata: Dict[str, Any]) -> ModelMetadataRecord:
    version = metadata["model_version"]
    existing = db.execute(
        select(ModelMetadataRecord).where(ModelMetadataRecord.model_version == version)
    ).scalar_one_or_none()
    best_metrics = metadata.get("best_model_evaluation", {}).get("metrics", {})
    payload = json.dumps(metadata)
    if existing:
        existing.metadata_json = payload
        db.flush()
        return existing

    rec = ModelMetadataRecord(
        model_version=version,
        model_name=metadata.get("selected_model_name", "Unknown"),
        dataset_name=metadata.get("dataset_name", "CICIDS2017"),
        macro_f1=float(best_metrics.get("macro_f1", 0.0)),
        weighted_f1=float(best_metrics.get("weighted_f1", 0.0)),
        accuracy=float(best_metrics.get("accuracy", 0.0)),
        metadata_json=payload,
    )
    db.add(rec)
    db.flush()
    return rec


def create_simulation_session(db: Session, session_id: str, dataset_name: str, speed: float) -> SimulationSession:
    sess = SimulationSession(
        session_id=session_id,
        dataset_name=dataset_name,
        status="RUNNING",
        playback_speed=speed,
        processed_events=0,
        malicious_events=0,
    )
    db.add(sess)
    db.flush()
    return sess
