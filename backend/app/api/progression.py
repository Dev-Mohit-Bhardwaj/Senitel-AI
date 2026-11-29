"""Temporal Attack Progression API endpoints."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.database.models import ProgressionCase
from backend.app.database.session import get_db

router = APIRouter(prefix="/api/progression", tags=["Attack Progression"])


@router.get("")
async def list_progression_cases(
    status: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    stmt = select(ProgressionCase).order_by(desc(ProgressionCase.risk_score), desc(ProgressionCase.updated_at)).limit(limit)
    if status and status.upper() != "ALL":
        stmt = stmt.where(ProgressionCase.status == status.upper())
    rows = list(db.execute(stmt).scalars().all())

    cases: List[Dict[str, Any]] = []
    for row in rows:
        try:
            cases.append(json.loads(row.payload_json))
        except json.JSONDecodeError:
            continue
    return {"count": len(cases), "items": cases}


@router.get("/{case_id}")
async def get_progression_case(case_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    row = db.execute(select(ProgressionCase).where(ProgressionCase.case_id == case_id)).scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail=f"Progression case {case_id} not found.")
    return json.loads(row.payload_json)
