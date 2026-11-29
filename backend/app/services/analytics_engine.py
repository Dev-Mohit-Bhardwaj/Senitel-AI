"""Database-driven SOC dashboard analytics and aggregation service."""

from __future__ import annotations

import json
from typing import Any, Dict, List

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from backend.app.database.models import (
    NetworkFlow,
    Prediction,
    ProgressionCase,
    SecurityAlert,
)
from backend.app.services.alert_engine import AlertEngine


def get_dashboard_overview(db: Session) -> Dict[str, Any]:
    total_flows = int(db.execute(select(func.count(Prediction.id))).scalar_one() or 0)
    benign_traffic = int(
        db.execute(select(func.count(Prediction.id)).where(Prediction.status == "BENIGN")).scalar_one() or 0
    )
    malicious_flows = int(
        db.execute(select(func.count(Prediction.id)).where(Prediction.status == "MALICIOUS")).scalar_one() or 0
    )
    active_alerts = int(
        db.execute(
            select(func.count(SecurityAlert.id)).where(SecurityAlert.status.in_(["NEW", "INVESTIGATING"]))
        ).scalar_one()
        or 0
    )
    critical_threats = int(
        db.execute(
            select(func.count(SecurityAlert.id)).where(SecurityAlert.severity == "CRITICAL")
        ).scalar_one()
        or 0
    )
    progression_cases_count = int(db.execute(select(func.count(ProgressionCase.id))).scalar_one() or 0)

    attack_dist = get_attack_distribution(db)
    severity_dist = get_severity_distribution(db)
    protocol_dist = get_protocol_distribution(db)
    top_sources = get_top_suspicious_sources(db)
    trends = get_traffic_trends(db)

    recent_alerts_rows = list(
        db.execute(select(SecurityAlert).order_by(desc(SecurityAlert.created_at)).limit(8)).scalars().all()
    )
    recent_alerts = [AlertEngine.serialize_alert(a) for a in recent_alerts_rows]

    recent_prog_rows = list(
        db.execute(select(ProgressionCase).order_by(desc(ProgressionCase.risk_score)).limit(6)).scalars().all()
    )
    recent_progression = []
    for row in recent_prog_rows:
        try:
            recent_progression.append(json.loads(row.payload_json))
        except json.JSONDecodeError:
            continue

    return {
        "kpis": {
            "total_flows": total_flows,
            "benign_traffic": benign_traffic,
            "malicious_flows": malicious_flows,
            "active_alerts": active_alerts,
            "critical_threats": critical_threats,
            "progression_cases": progression_cases_count,
        },
        "attack_distribution": attack_dist,
        "severity_distribution": severity_dist,
        "protocol_distribution": protocol_dist,
        "top_suspicious_sources": top_sources,
        "traffic_trends": trends,
        "recent_alerts": recent_alerts,
        "recent_progression_cases": recent_progression,
    }


def get_attack_distribution(db: Session) -> List[Dict[str, Any]]:
    rows = db.execute(
        select(Prediction.predicted_label, func.count(Prediction.id))
        .group_by(Prediction.predicted_label)
        .order_by(desc(func.count(Prediction.id)))
    ).all()
    return [{"category": str(lbl), "count": int(cnt)} for lbl, cnt in rows]


def get_severity_distribution(db: Session) -> List[Dict[str, Any]]:
    rows = db.execute(
        select(SecurityAlert.severity, func.count(SecurityAlert.id))
        .group_by(SecurityAlert.severity)
        .order_by(desc(func.count(SecurityAlert.id)))
    ).all()
    return [{"severity": str(sev), "count": int(cnt)} for sev, cnt in rows]


def get_protocol_distribution(db: Session) -> List[Dict[str, Any]]:
    rows = db.execute(
        select(NetworkFlow.protocol, func.count(NetworkFlow.id))
        .group_by(NetworkFlow.protocol)
        .order_by(desc(func.count(NetworkFlow.id)))
        .limit(10)
    ).all()
    proto_map = {"6": "TCP (6)", "17": "UDP (17)", "1": "ICMP (1)", "0": "HOPOPT (0)"}
    result = []
    for proto, cnt in rows:
        key = str(proto) if proto is not None else "Unknown"
        label = proto_map.get(key, key)
        result.append({"protocol": label, "count": int(cnt)})
    return result


def get_top_suspicious_sources(db: Session, limit: int = 8) -> List[Dict[str, Any]]:
    rows = db.execute(
        select(
            NetworkFlow.source_ip,
            func.count(Prediction.id),
            func.avg(Prediction.confidence),
        )
        .join(Prediction, Prediction.flow_db_id == NetworkFlow.id)
        .where(Prediction.status == "MALICIOUS", NetworkFlow.source_ip.is_not(None))
        .group_by(NetworkFlow.source_ip)
        .order_by(desc(func.count(Prediction.id)))
        .limit(limit)
    ).all()
    return [
        {
            "source_ip": str(ip),
            "malicious_flows": int(cnt),
            "avg_confidence": round(float(avg_c or 0.0), 4),
        }
        for ip, cnt, avg_c in rows
    ]


def get_traffic_trends(db: Session, bucket_limit: int = 24) -> List[Dict[str, Any]]:
    rows = db.execute(
        select(
            Prediction.status,
            Prediction.event_timestamp,
            Prediction.created_at,
        )
        .order_by(Prediction.id.desc())
        .limit(800)
    ).all()

    if not rows:
        return []

    buckets: Dict[str, Dict[str, Any]] = {}
    for status, ev_ts, created_at in reversed(rows):
        ts_str = ev_ts or (created_at.strftime("%Y-%m-%dT%H:%M") if created_at else "unknown")
        bucket = str(ts_str)[:16]
        if bucket not in buckets:
            buckets[bucket] = {"time": bucket, "benign": 0, "malicious": 0, "total": 0}
        if status == "BENIGN":
            buckets[bucket]["benign"] += 1
        else:
            buckets[bucket]["malicious"] += 1
        buckets[bucket]["total"] += 1

    items = list(buckets.values())
    return items[-bucket_limit:]
