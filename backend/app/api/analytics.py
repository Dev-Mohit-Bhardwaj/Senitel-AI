"""SOC Dashboard overview and real-time analytics API endpoints."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.database.session import get_db
from backend.app.services.analytics_engine import (
    get_attack_distribution,
    get_dashboard_overview,
    get_traffic_trends,
)

router = APIRouter(prefix="/api", tags=["Analytics & Dashboard"])


@router.get("/dashboard/overview")
async def dashboard_overview(db: Session = Depends(get_db)) -> Dict[str, Any]:
    return get_dashboard_overview(db)


@router.get("/analytics/attack-distribution")
async def attack_distribution(db: Session = Depends(get_db)) -> Dict[str, Any]:
    items = get_attack_distribution(db)
    return {"items": items}


@router.get("/analytics/traffic-trends")
async def traffic_trends(db: Session = Depends(get_db)) -> Dict[str, Any]:
    items = get_traffic_trends(db)
    return {"items": items}
