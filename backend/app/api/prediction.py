"""Single-flow and batch CSV attack classification endpoints."""

from __future__ import annotations

import asyncio
import csv
import io
import uuid
from pathlib import Path
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.database.models import NetworkFlow, Prediction
from backend.app.database.repository import (
    create_flow_and_prediction,
    record_attack_event,
    upsert_progression_case,
)
from backend.app.database.session import get_db
from backend.app.schemas.prediction import FlowPredictRequest, FlowPredictResponse
from backend.app.services.alert_engine import AlertEngine
from backend.app.services.classifier import ClassifierService
from backend.app.services.progression_engine import (
    AttackProgressionEngine,
    SecurityEventRecord,
    map_attack_stage,
)
from backend.app.services.threat_intelligence import ThreatIntelligenceService
from ml_engine.preprocessing.loader import read_csv_robust
from ml_engine.preprocessing.validator import extract_event_metadata, validate_dataframe_schema

router = APIRouter(prefix="/api", tags=["Classification"])

_alert_engine = AlertEngine()
_intel_service = ThreatIntelligenceService()
_prog_engine = AttackProgressionEngine()


@router.post("/predict", response_model=FlowPredictResponse)
async def predict_single_flow(
    payload: FlowPredictRequest,
    db: Session = Depends(get_db),
) -> FlowPredictResponse:
    classifier = ClassifierService.get_instance()
    if not classifier.is_ready:
        raise HTTPException(
            status_code=503,
            detail="Trained ML model not loaded yet. Train via Dataset Laboratory or scripts/train_models.py.",
        )

    merged_features = dict(payload.features)
    if payload.destination_port is not None and "Destination Port" not in merged_features:
        merged_features["Destination Port"] = payload.destination_port
    if payload.source_port is not None and "Source Port" not in merged_features:
        merged_features["Source Port"] = payload.source_port
    if payload.protocol is not None and "Protocol" not in merged_features:
        merged_features["Protocol"] = payload.protocol

    result = classifier.predict_single(
        merged_features,
        flow_id=payload.flow_id,
        timestamp=payload.timestamp,
    )

    create_flow_and_prediction(
        db,
        flow_data={
            "flow_id": result["flow_id"],
            "source_ip": payload.source_ip,
            "destination_ip": payload.destination_ip,
            "source_port": payload.source_port,
            "destination_port": payload.destination_port,
            "protocol": payload.protocol,
            "flow_duration": merged_features.get("Flow Duration"),
            "total_fwd_packets": merged_features.get("Total Fwd Packets"),
            "total_bwd_packets": merged_features.get("Total Backward Packets"),
            "traffic_source": payload.traffic_source,
            "timestamp": result["timestamp"],
            "features_summary": result["feature_highlights"],
        },
        prediction_data=result,
    )

    alert_id: str | None = None
    case_id: str | None = None
    intel: Dict[str, Any] = {}

    if result["status"] == "MALICIOUS":
        intel = _intel_service.map_attack_to_intelligence(
            result["prediction"],
            result["confidence"],
            destination_port=payload.destination_port,
        )
        # Correlate against recent suspicious events from DB
        recent_rows = list(
            db.execute(
                select(Prediction, NetworkFlow)
                .join(NetworkFlow, Prediction.flow_db_id == NetworkFlow.id)
                .where(Prediction.status == "MALICIOUS")
                .order_by(desc(Prediction.id))
                .limit(60)
            ).all()
        )
        records: List[SecurityEventRecord] = []
        for pr, fl in reversed(recent_rows):
            records.append(
                SecurityEventRecord(
                    event_id=f"EVT-{pr.id}",
                    flow_id=pr.flow_id,
                    prediction=pr.predicted_label,
                    confidence=float(pr.confidence),
                    timestamp_raw=pr.event_timestamp,
                    source_ip=fl.source_ip,
                    destination_ip=fl.destination_ip,
                    source_port=fl.source_port,
                    destination_port=fl.destination_port,
                    protocol=fl.protocol,
                )
            )
        cases = _prog_engine.analyze_events(records)
        for c in cases:
            upsert_progression_case(db, c)
            if any(t["flow_id"] == result["flow_id"] for t in c["timeline"]):
                case_id = c["case_id"]

        record_attack_event(
            db,
            {
                "event_id": f"EVT-{uuid.uuid4().hex[:8].upper()}",
                "flow_id": result["flow_id"],
                "attack_category": result["prediction"],
                "attack_stage": map_attack_stage(result["prediction"]),
                "confidence": result["confidence"],
                "source_ip": payload.source_ip,
                "destination_ip": payload.destination_ip,
                "destination_port": payload.destination_port,
                "protocol": payload.protocol,
                "timestamp": result["timestamp"],
                "case_id": case_id,
            },
        )
        alert_obj = _alert_engine.maybe_create_alert(
            db,
            flow_id=result["flow_id"],
            prediction=result["prediction"],
            confidence=result["confidence"],
            severity=result["severity"],
            source_ip=payload.source_ip,
            destination_ip=payload.destination_ip,
            source_port=payload.source_port,
            destination_port=payload.destination_port,
            protocol=payload.protocol,
            timestamp=result["timestamp"],
            traffic_source=payload.traffic_source,
            progression_case_id=case_id,
            bypass_cooldown=True,
        )
        if alert_obj:
            alert_id = alert_obj.alert_id

    db.commit()

    return FlowPredictResponse(
        flow_id=result["flow_id"],
        prediction=result["prediction"],
        confidence=result["confidence"],
        confidence_interpretation=result["confidence_interpretation"],
        confidence_warning=result["confidence_warning"],
        severity=result["severity"],
        status=result["status"],
        timestamp=result["timestamp"],
        model_version=result["model_version"],
        traffic_source=payload.traffic_source,
        class_probabilities=result["class_probabilities"],
        alert_generated=alert_id,
        progression_case_id=case_id,
        threat_intelligence=intel,
        feature_highlights=result["feature_highlights"],
    )


@router.post("/predict/batch")
async def predict_batch_csv(
    file: UploadFile = File(...),
    max_rows: int = Query(default=500, ge=1, le=5000),
    download_csv: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    classifier = ClassifierService.get_instance()
    if not classifier.is_ready:
        raise HTTPException(
            status_code=503,
            detail="Trained ML model not loaded yet. Train via Dataset Laboratory or scripts/train_models.py.",
        )
    if not file.filename or Path(file.filename).suffix.lower() != ".csv":
        raise HTTPException(status_code=400, detail="Only .csv files are supported for batch prediction.")

    settings = get_settings()
    tmp_path = settings.DATA_DIR / "processed" / f"_batch_{uuid.uuid4().hex[:8]}.csv"
    try:
        raw_bytes = await file.read()
        if len(raw_bytes) > 50 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Batch CSV exceeds 50 MB limit.")
        tmp_path.write_bytes(raw_bytes)
        df = await asyncio.to_thread(read_csv_robust, tmp_path, max_rows)
        df = df.dropna(how="all").head(max_rows).reset_index(drop=True)

        validation = validate_dataframe_schema(
            df, required_features=classifier.get_expected_raw_features(), require_label=False
        )
        if not validation["valid"]:
            raise HTTPException(status_code=422, detail={"message": "Schema validation failed", "validation": validation})

        preds = await asyncio.to_thread(classifier.predict_batch_dataframe, df)
        meta_df = extract_event_metadata(df)

        enriched_rows: List[Dict[str, Any]] = []
        for idx, p in enumerate(preds):
            m = meta_df.iloc[idx]
            src_ip = None if str(m["source_ip"]) in ("None", "nan") else str(m["source_ip"])
            dst_ip = None if str(m["destination_ip"]) in ("None", "nan") else str(m["destination_ip"])
            dst_port = None if str(m["destination_port"]) == "nan" else int(m["destination_port"])
            proto = None if str(m["protocol"]) in ("None", "nan") else str(m["protocol"])

            create_flow_and_prediction(
                db,
                flow_data={
                    "flow_id": p["flow_id"],
                    "source_ip": src_ip,
                    "destination_ip": dst_ip,
                    "destination_port": dst_port,
                    "protocol": proto,
                    "traffic_source": "BATCH_CSV_UPLOAD",
                    "timestamp": p["timestamp"],
                    "features_summary": p["feature_highlights"],
                },
                prediction_data=p,
            )
            if p["status"] == "MALICIOUS":
                _alert_engine.maybe_create_alert(
                    db,
                    flow_id=p["flow_id"],
                    prediction=p["prediction"],
                    confidence=p["confidence"],
                    severity=p["severity"],
                    source_ip=src_ip,
                    destination_ip=dst_ip,
                    destination_port=dst_port,
                    protocol=proto,
                    timestamp=p["timestamp"],
                    traffic_source="BATCH_CSV_UPLOAD",
                )
            enriched_rows.append(
                {
                    **p,
                    "source_ip": src_ip,
                    "destination_ip": dst_ip,
                    "destination_port": dst_port,
                    "protocol": proto,
                }
            )
        db.commit()

        if download_csv:
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(
                ["flow_id", "prediction", "status", "severity", "confidence", "source_ip", "destination_ip", "destination_port", "timestamp"]
            )
            for r in enriched_rows:
                writer.writerow(
                    [r["flow_id"], r["prediction"], r["status"], r["severity"], r["confidence"], r["source_ip"], r["destination_ip"], r["destination_port"], r["timestamp"]]
                )
            return StreamingResponse(
                iter([buf.getvalue()]),
                media_type="text/csv",
                headers={"Content-Disposition": "attachment; filename=sentinel_batch_predictions.csv"},
            )

        summary: Dict[str, int] = {}
        for r in enriched_rows:
            summary[r["prediction"]] = summary.get(r["prediction"], 0) + 1

        return {
            "total_predicted": len(enriched_rows),
            "validation": validation,
            "category_summary": summary,
            "results": enriched_rows,
        }
    finally:
        tmp_path.unlink(missing_ok=True)


@router.get("/predictions/history")
async def get_prediction_history(
    limit: int = Query(default=50, ge=1, le=200),
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    stmt = (
        select(Prediction, NetworkFlow)
        .join(NetworkFlow, Prediction.flow_db_id == NetworkFlow.id)
        .order_by(desc(Prediction.id))
        .limit(limit)
    )
    if status and status.upper() != "ALL":
        stmt = stmt.where(Prediction.status == status.upper())

    rows = db.execute(stmt).all()
    items = []
    for pred, flow in rows:
        items.append(
            {
                "id": pred.id,
                "flow_id": pred.flow_id,
                "prediction": pred.predicted_label,
                "actual_label": pred.actual_label,
                "confidence": round(float(pred.confidence), 4),
                "severity": pred.severity,
                "status": pred.status,
                "model_version": pred.model_version,
                "confidence_warning": pred.confidence_warning,
                "traffic_source": pred.traffic_source,
                "timestamp": pred.event_timestamp,
                "source_ip": flow.source_ip,
                "destination_ip": flow.destination_ip,
                "destination_port": flow.destination_port,
                "protocol": flow.protocol,
                "created_at": pred.created_at.isoformat() if pred.created_at else "",
            }
        )
    return {"count": len(items), "items": items}
