"""Maintenance records API."""
from __future__ import annotations

from collections import Counter
from typing import Any

from fastapi import APIRouter, Query

from app.api.deps import ok
from app.database.repository import repository

router = APIRouter(prefix="/maintenance", tags=["maintenance"])


@router.get("")
def list_maintenance(
    battery_id: str | None = None,
    priority: str | None = None,
    status: str | None = None,
    limit: int = Query(200, ge=1, le=1000),
) -> dict[str, Any]:
    query: dict[str, Any] = {}
    if battery_id:
        query["battery_id"] = battery_id
    if priority:
        query["maintenance_priority"] = priority
    if status:
        query["status"] = status
    records = repository.find("maintenance_records", query, sort={"created_at": -1}, limit=limit)
    return ok(records, {"count": len(records)})


@router.get("/summary")
def maintenance_summary() -> dict[str, Any]:
    records = repository.find("maintenance_records", limit=1200)
    latest: dict[str, dict[str, Any]] = {}
    for record in sorted(records, key=lambda item: item.get("created_at", "")):
        latest[record["battery_id"]] = record
    priorities = Counter(record.get("maintenance_priority") for record in latest.values())
    return ok({
        "total_recommendations": len(records),
        "units_with_recommendations": len(latest),
        "priority_breakdown": [{"name": key, "value": value} for key, value in priorities.most_common()],
        "latest_per_unit": sorted(latest.values(), key=lambda item: item.get("created_at", ""), reverse=True),
    })
