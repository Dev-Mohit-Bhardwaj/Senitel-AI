"""Pydantic schemas for simulation, progression, and monitoring events."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class SimulationStartRequest(BaseModel):
    dataset_path: Optional[str] = Field(
        default=None,
        description="Optional path or filename in data/sample or data/raw to replay",
    )
    playback_speed: float = Field(default=1.0, ge=0.5, le=10.0)
    max_events: int = Field(default=400, ge=10, le=5000)


class SimulationSpeedRequest(BaseModel):
    playback_speed: float = Field(ge=0.5, le=10.0)


class SimulationStatusResponse(BaseModel):
    session_id: Optional[str] = None
    state: str
    data_mode: str = "SIMULATED_DATA_REPLAY"
    dataset_name: Optional[str] = None
    playback_speed: float = 1.0
    processed_events: int = 0
    total_events: int = 0
    malicious_events: int = 0
    progress_percent: float = 0.0


class ProgressionCaseSummary(BaseModel):
    case_id: str
    correlation_key: str
    correlation_type: str
    status: str
    risk_score: float
    event_count: int
    mean_confidence: float
    window_span_seconds: float
    first_seen: Optional[str] = None
    last_seen: Optional[str] = None
    source_ips: List[str] = Field(default_factory=list)
    destination_ips: List[str] = Field(default_factory=list)
    attack_stages: List[str] = Field(default_factory=list)
    attack_categories: List[str] = Field(default_factory=list)
    evidence: List[str] = Field(default_factory=list)
    matched_transitions: List[Dict[str, Any]] = Field(default_factory=list)
    timeline: List[Dict[str, Any]] = Field(default_factory=list)
    disclaimer: str
