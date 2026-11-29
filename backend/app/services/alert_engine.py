"""Alert generation, deduplication/cooldown, threat enrichment, and CSV export."""

from __future__ import annotations

import csv
import io
import json
import time
import uuid
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.database.models import SecurityAlert
from backend.app.services.threat_intelligence import ThreatIntelligenceService


def _safe_csv_cell(value: Any) -> str:
    """Prevent CSV formula injection on exported spreadsheets."""
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@"):
        return "'" + text
    return text


class AlertEngine:
    """Generates deduplicated alerts with configurable cooldown and Threat Intel enrichment."""

    def __init__(self, cooldown_seconds: Optional[int] = None) -> None:
        settings = get_settings()
        self.cooldown_seconds = (
            cooldown_seconds if cooldown_seconds is not None else settings.ALERT_COOLDOWN_SECONDS
        )
        self._last_alert_ts: Dict[tuple[str, Optional[str], Optional[str]], float] = {}
        self._intel = ThreatIntelligenceService()

    def reset_cooldowns(self) -> None:
        self._last_alert_ts.clear()

    def maybe_create_alert(
        self,
        db: Session,
        flow_id: str,
        prediction: str,
        confidence: float,
        severity: str,
        source_ip: Optional[str] = None,
        destination_ip: Optional[str] = None,
        source_port: Optional[int] = None,
        destination_port: Optional[int] = None,
        protocol: Optional[str] = None,
        timestamp: Optional[str] = None,
        traffic_source: str = "API_SUBMISSION",
        progression_case_id: Optional[str] = None,
        bypass_cooldown: bool = False,
    ) -> Optional[SecurityAlert]:
        norm = prediction.strip().upper()
        if norm in ("BENIGN", "NORMAL"):
            return None

        key = (norm, source_ip, destination_ip)
        now = time.monotonic()
        last = self._last_alert_ts.get(key)
        if not bypass_cooldown and last is not None and (now - last) < self.cooldown_seconds:
            return None

        self._last_alert_ts[key] = now

        intel = self._intel.map_attack_to_intelligence(
            attack_category=prediction,
            confidence=confidence,
            destination_port=destination_port,
        )

        alert = SecurityAlert(
            alert_id=f"ALT-{uuid.uuid4().hex[:10].upper()}",
            flow_id=flow_id,
            attack_category=prediction,
            confidence=round(float(confidence), 4),
            severity=severity.upper(),
            status="NEW",
            source_ip=source_ip,
            destination_ip=destination_ip,
            source_port=source_port,
            destination_port=destination_port,
            protocol=protocol,
            progression_case_id=progression_case_id,
            threat_intel_json=json.dumps(intel),
            traffic_source=traffic_source,
            event_timestamp=timestamp,
        )
        db.add(alert)
        db.flush()
        return alert

    @staticmethod
    def serialize_alert(alert: SecurityAlert) -> Dict[str, Any]:
        intel: Dict[str, Any] = {}
        if alert.threat_intel_json:
            try:
                intel = json.loads(alert.threat_intel_json)
            except json.JSONDecodeError:
                intel = {}
        return {
            "alert_id": alert.alert_id,
            "flow_id": alert.flow_id,
            "attack_category": alert.attack_category,
            "confidence": round(float(alert.confidence), 4),
            "severity": alert.severity,
            "status": alert.status,
            "source_ip": alert.source_ip,
            "destination_ip": alert.destination_ip,
            "source_port": alert.source_port,
            "destination_port": alert.destination_port,
            "protocol": alert.protocol,
            "progression_case_id": alert.progression_case_id,
            "threat_intelligence": intel,
            "notes": alert.notes,
            "traffic_source": alert.traffic_source,
            "event_timestamp": alert.event_timestamp,
            "created_at": alert.created_at.isoformat() if alert.created_at else "",
            "updated_at": alert.updated_at.isoformat() if alert.updated_at else "",
        }

    @staticmethod
    def export_alerts_csv(alerts: list[SecurityAlert]) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(
            [
                "alert_id",
                "created_at",
                "event_timestamp",
                "attack_category",
                "severity",
                "status",
                "confidence",
                "source_ip",
                "destination_ip",
                "destination_port",
                "protocol",
                "flow_id",
                "progression_case_id",
                "traffic_source",
                "notes",
            ]
        )
        for a in alerts:
            writer.writerow(
                [
                    _safe_csv_cell(a.alert_id),
                    _safe_csv_cell(a.created_at.isoformat() if a.created_at else ""),
                    _safe_csv_cell(a.event_timestamp),
                    _safe_csv_cell(a.attack_category),
                    _safe_csv_cell(a.severity),
                    _safe_csv_cell(a.status),
                    _safe_csv_cell(a.confidence),
                    _safe_csv_cell(a.source_ip),
                    _safe_csv_cell(a.destination_ip),
                    _safe_csv_cell(a.destination_port),
                    _safe_csv_cell(a.protocol),
                    _safe_csv_cell(a.flow_id),
                    _safe_csv_cell(a.progression_case_id),
                    _safe_csv_cell(a.traffic_source),
                    _safe_csv_cell(a.notes),
                ]
            )
        return output.getvalue()
