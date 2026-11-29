"""Pydantic schemas for prediction requests and responses."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class FlowPredictRequest(BaseModel):
    flow_id: Optional[str] = Field(default=None, description="Optional client flow identifier")
    source_ip: Optional[str] = None
    destination_ip: Optional[str] = None
    source_port: Optional[int] = None
    destination_port: Optional[int] = None
    protocol: Optional[str] = None
    timestamp: Optional[str] = None
    features: Dict[str, Any] = Field(default_factory=dict, description="Network flow feature dictionary")
    traffic_source: str = Field(default="API_SUBMISSION")


class FlowPredictResponse(BaseModel):
    flow_id: str
    prediction: str
    confidence: float
    confidence_interpretation: str
    confidence_warning: Optional[str] = None
    severity: str
    status: str
    timestamp: str
    model_version: str
    traffic_source: str
    class_probabilities: Dict[str, float] = Field(default_factory=dict)
    alert_generated: Optional[str] = None
    progression_case_id: Optional[str] = None
    threat_intelligence: Dict[str, Any] = Field(default_factory=dict)
    feature_highlights: Dict[str, Any] = Field(default_factory=dict)


class PredictionHistoryItem(BaseModel):
    id: int
    flow_id: str
    prediction: str
    actual_label: Optional[str] = None
    confidence: float
    severity: str
    status: str
    model_version: str
    traffic_source: str
    timestamp: Optional[str] = None
    source_ip: Optional[str] = None
    destination_ip: Optional[str] = None
    destination_port: Optional[int] = None
    protocol: Optional[str] = None
    created_at: str
