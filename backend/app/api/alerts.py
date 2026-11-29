"""Security Alert Management API endpoints."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database.models import SecurityAlert
from backend.app.database.repository import list_alerts_paginated
from backend.app.database.session import get_db
from backend.app.schemas.alert import AlertUpdateRequest, PaginatedAlertsResponse, SecurityAlertSchema
from backend.app.services.alert_engine import AlertEngine

router = APIRouter(prefix="/api/alerts", tags=["Alerts"])


@router.get("", response_model=PaginatedAlertsResponse)
async def get_alerts(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    severity: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    sort_by: str = Query(default="created_at"),
    sort_dir: str = Query(default="desc"),
    db: Session = Depends(get_db),
) -> PaginatedAlertsResponse:
    items, total = list_alerts_paginated(
        db,
        page=page,
        page_size=page_size,
        severity=severity,
        status=status,
        search=search,
        date_from=date_from,
        date_to=date_to,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )
    serialized = [SecurityAlertSchema(**AlertEngine.serialize_alert(a)) for a in items]
    return PaginatedAlertsResponse(total=total, page=page, page_size=page_size, items=serialized)


@router.get("/export")
async def export_alerts_csv(
    severity: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    items, _ = list_alerts_paginated(
        db,
        page=1,
        page_size=2000,
        severity=severity,
        status=status,
        search=search,
    )
    csv_text = AlertEngine.export_alerts_csv(items)
    return StreamingResponse(
        iter([csv_text]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=sentinel_security_alerts.csv"},
    )


@router.get("/{alert_id}", response_model=SecurityAlertSchema)
async def get_alert_detail(alert_id: str, db: Session = Depends(get_db)) -> SecurityAlertSchema:
    alert = db.execute(select(SecurityAlert).where(SecurityAlert.alert_id == alert_id)).scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found.")
    return SecurityAlertSchema(**AlertEngine.serialize_alert(alert))


@router.patch("/{alert_id}", response_model=SecurityAlertSchema)
async def update_alert_status(
    alert_id: str,
    payload: AlertUpdateRequest,
    db: Session = Depends(get_db),
) -> SecurityAlertSchema:
    alert = db.execute(select(SecurityAlert).where(SecurityAlert.alert_id == alert_id)).scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found.")
    alert.status = payload.status
    if payload.notes is not None:
        alert.notes = payload.notes
    db.commit()
    db.refresh(alert)
    return SecurityAlertSchema(**AlertEngine.serialize_alert(alert))
