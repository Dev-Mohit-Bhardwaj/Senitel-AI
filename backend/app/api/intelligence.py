"""Threat Intelligence API endpoints (MITRE ATT&CK, CAPEC, CVE/NVD)."""

from __future__ import annotations

import asyncio
from typing import Any, Dict, Optional

from fastapi import APIRouter, Query

from backend.app.services.threat_intelligence import ThreatIntelligenceService

router = APIRouter(prefix="/api/intelligence", tags=["Threat Intelligence"])
_service = ThreatIntelligenceService()


@router.get("/mitre")
async def get_mitre_intelligence(
    query: Optional[str] = Query(default=None),
    tactic: Optional[str] = Query(default=None),
    sync_live: bool = Query(default=False),
) -> Dict[str, Any]:
    return await asyncio.to_thread(_service.get_mitre_techniques, query, tactic, sync_live)


@router.get("/capec")
async def get_capec_intelligence(
    query: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
) -> Dict[str, Any]:
    return await asyncio.to_thread(_service.get_capec_patterns, query, severity)


@router.get("/cve")
async def get_cve_intelligence(
    cve_id: Optional[str] = Query(default=None),
    keyword: Optional[str] = Query(default=None),
    limit: int = Query(default=10, ge=1, le=20),
) -> Dict[str, Any]:
    return await asyncio.to_thread(_service.lookup_cve, cve_id, keyword, limit)
