"""Fault log API."""
from __future__ import annotations

from collections import Counter
from typing import Any

from fastapi import APIRouter, Query

from app.api.deps import ok
from app.database.repository import repository

router = APIRouter(prefix="/faults", tags=["faults"])


@router.get("")
def list_faults(
    battery_id: str | None = None,
    severity: str | None = None,
    category: str | None = None,
    limit: int = Query(200, ge=1, le=1000),
) -> dict[str, Any]:
    query: dict[str, Any] = {}
    if battery_id:
        query["battery_id"] = battery_id
    if severity:
        query["severity"] = severity.lower()
    if category:
        query["category"] = category
    faults = repository.find("fault_logs", query, sort={"detected_at": -1}, limit=limit)
    return ok(faults, {"count": len(faults)})


@router.get("/stats")
def fault_stats() -> dict[str, Any]:
    faults = repository.find("fault_logs", limit=4000)
    by_category = Counter(fault.get("category") for fault in faults)
    by_severity = Counter(fault.get("severity") for fault in faults)
    by_battery = Counter(fault.get("battery_id") for fault in faults)
    return ok({
        "total": len(faults),
        "by_category": [{"name": key, "value": value} for key, value in by_category.most_common()],
        "by_severity": [{"name": key, "value": value} for key, value in by_severity.most_common()],
        "by_battery": [{"name": key, "value": value} for key, value in by_battery.most_common(12)],
    })
