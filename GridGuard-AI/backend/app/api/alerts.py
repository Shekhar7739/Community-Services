"""Alert management API."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import ok
from app.database.repository import repository, utc_now

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("")
def list_alerts(
    battery_id: str | None = None,
    category: str | None = None,
    resolved: str | None = None,
    limit: int = Query(200, ge=1, le=1000),
) -> dict[str, Any]:
    query: dict[str, Any] = {}
    if battery_id:
        query["battery_id"] = battery_id
    if category:
        query["category"] = category.lower()
    if resolved is not None:
        query["resolved"] = resolved.lower() == "true"
    alerts = repository.find("alerts", query, sort={"created_at": -1}, limit=limit)
    return ok(alerts, {"count": len(alerts)})


@router.get("/stats")
def alert_stats() -> dict[str, Any]:
    alerts = repository.find("alerts", limit=2000)
    return ok({
        "total": len(alerts),
        "active": len([alert for alert in alerts if not alert.get("resolved")]),
        "critical": len([alert for alert in alerts if alert.get("severity") == "critical" and not alert.get("resolved")]),
        "warning": len([alert for alert in alerts if alert.get("severity") == "warning" and not alert.get("resolved")]),
        "information": len([alert for alert in alerts if alert.get("severity") == "info" and not alert.get("resolved")]),
        "resolved": len([alert for alert in alerts if alert.get("resolved")]),
    })


@router.patch("/{alert_id}/resolve")
def resolve_alert(alert_id: str) -> dict[str, Any]:
    alert = repository.find_one("alerts", {"alert_id": alert_id})
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    repository.update_one("alerts", {"alert_id": alert_id}, {"$set": {
        "resolved": True,
        "resolved_at": utc_now(),
    }})
    return ok(repository.find_one("alerts", {"alert_id": alert_id}))
