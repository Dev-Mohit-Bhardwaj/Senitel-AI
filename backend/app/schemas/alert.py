"""Pydantic schemas for security alerts and alert management."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


AlertStatusType = Literal["NEW", "INVESTIGATING", "RESOLVED", "FALSE_POSITIVE"]


class AlertUpdateRequest(BaseModel):
    status: AlertStatusType
    notes: Optional[str] = Field(default=None, max_length=1000)


class SecurityAlertSchema(BaseModel):
    alert_id: str
    flow_id: str
    attack_category: str
    confidence: float
    severity: str
    status: str
    source_ip: Optional[str] = None
    destination_ip: Optional[str] = None
    source_port: Optional[int] = None
    destination_port: Optional[int] = None
    protocol: Optional[str] = None
    progression_case_id: Optional[str] = None
    threat_intelligence: Dict[str, Any] = Field(default_factory=dict)
    notes: Optional[str] = None
    traffic_source: str
    event_timestamp: Optional[str] = None
    created_at: str
    updated_at: str


class PaginatedAlertsResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[SecurityAlertSchema]
