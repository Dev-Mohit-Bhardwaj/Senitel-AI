"""SQLAlchemy ORM models for SENTINEL AI (UTC timestamps, indexed queries)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class NetworkFlow(Base):
    __tablename__ = "network_flows"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    flow_id: Mapped[str] = mapped_column(String(128), index=True)
    source_ip: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    destination_ip: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    source_port: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    destination_port: Mapped[Optional[int]] = mapped_column(Integer, index=True, nullable=True)
    protocol: Mapped[Optional[str]] = mapped_column(String(32), index=True, nullable=True)
    flow_duration: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_fwd_packets: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_bwd_packets: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    traffic_source: Mapped[str] = mapped_column(String(32), default="API_SUBMISSION", index=True)
    event_timestamp: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    features_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)

    predictions: Mapped[list["Prediction"]] = relationship(back_populates="flow", cascade="all, delete-orphan")


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    flow_db_id: Mapped[int] = mapped_column(ForeignKey("network_flows.id"), index=True)
    flow_id: Mapped[str] = mapped_column(String(128), index=True)
    predicted_label: Mapped[str] = mapped_column(String(128), index=True)
    actual_label: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    confidence: Mapped[float] = mapped_column(Float)
    severity: Mapped[str] = mapped_column(String(32), index=True)
    status: Mapped[str] = mapped_column(String(32), index=True)
    model_version: Mapped[str] = mapped_column(String(64), default="unknown")
    confidence_warning: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    probabilities_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    traffic_source: Mapped[str] = mapped_column(String(32), default="API_SUBMISSION", index=True)
    event_timestamp: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)

    flow: Mapped["NetworkFlow"] = relationship(back_populates="predictions")


class SecurityAlert(Base):
    __tablename__ = "security_alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alert_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    flow_id: Mapped[str] = mapped_column(String(128), index=True)
    attack_category: Mapped[str] = mapped_column(String(128), index=True)
    confidence: Mapped[float] = mapped_column(Float)
    severity: Mapped[str] = mapped_column(String(32), index=True)
    status: Mapped[str] = mapped_column(String(32), default="NEW", index=True)
    source_ip: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    destination_ip: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    source_port: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    destination_port: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    protocol: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    progression_case_id: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    threat_intel_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    traffic_source: Mapped[str] = mapped_column(String(32), default="SIMULATED_REPLAY", index=True)
    event_timestamp: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class AttackEvent(Base):
    __tablename__ = "attack_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    flow_id: Mapped[str] = mapped_column(String(128), index=True)
    attack_category: Mapped[str] = mapped_column(String(128), index=True)
    attack_stage: Mapped[str] = mapped_column(String(64), index=True)
    confidence: Mapped[float] = mapped_column(Float)
    source_ip: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    destination_ip: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    destination_port: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    protocol: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    event_timestamp: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    case_id: Mapped[Optional[str]] = mapped_column(String(64), ForeignKey("progression_cases.case_id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)


class ProgressionCase(Base):
    __tablename__ = "progression_cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    correlation_key: Mapped[str] = mapped_column(String(128), index=True)
    correlation_type: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(64), index=True)
    risk_score: Mapped[float] = mapped_column(Float, index=True)
    event_count: Mapped[int] = mapped_column(Integer)
    mean_confidence: Mapped[float] = mapped_column(Float)
    window_span_seconds: Mapped[float] = mapped_column(Float)
    first_seen: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    last_seen: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    payload_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class ThreatIntelligenceRecord(Base):
    __tablename__ = "threat_intelligence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String(32), index=True)
    external_id: Mapped[str] = mapped_column(String(64), index=True)
    title: Mapped[str] = mapped_column(String(256))
    severity: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    payload_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ModelMetadataRecord(Base):
    __tablename__ = "model_metadata"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_version: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    model_name: Mapped[str] = mapped_column(String(128))
    dataset_name: Mapped[str] = mapped_column(String(64))
    macro_f1: Mapped[float] = mapped_column(Float)
    weighted_f1: Mapped[float] = mapped_column(Float)
    accuracy: Mapped[float] = mapped_column(Float)
    metadata_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class SimulationSession(Base):
    __tablename__ = "simulation_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    dataset_name: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(32), index=True)
    playback_speed: Mapped[float] = mapped_column(Float, default=1.0)
    processed_events: Mapped[int] = mapped_column(Integer, default=0)
    malicious_events: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
