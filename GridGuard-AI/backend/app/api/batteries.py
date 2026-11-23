"""Battery fleet management API."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import ok
from app.database.repository import repository

router = APIRouter(prefix="/batteries", tags=["batteries"])

ALLOWED_SORT = {
    "battery_id", "soh", "soc", "temperature", "status",
    "predicted_rul_days", "nominal_capacity_kwh", "last_update",
}


def _clean(battery: dict[str, Any]) -> dict[str, Any]:
    battery.pop("_id", None)
    return battery


@router.get("")
def list_batteries(
    search: str | None = None,
    status: str | None = None,
    sort_by: str = "battery_id",
    order: str = "asc",
) -> dict[str, Any]:
    query: dict[str, Any] = {}
    if status and status.lower() != "all":
        query["status"] = status.lower()
    batteries = repository.find("battery_units", query)
    if search:
        needle = search.lower()
        batteries = [
            battery for battery in batteries
            if needle in " ".join(str(battery.get(key, "")) for key in
                                  ("battery_id", "battery_type", "site", "status")).lower()
        ]
    if sort_by not in ALLOWED_SORT:
        sort_by = "battery_id"
    batteries.sort(key=lambda battery: (battery.get(sort_by) is None, battery.get(sort_by, "")),
                   reverse=order.lower() == "desc")
    return ok([_clean(battery) for battery in batteries], {"total": len(batteries)})


@router.get("/{battery_id}")
def get_battery(battery_id: str) -> dict[str, Any]:
    battery = repository.find_one("battery_units", {"battery_id": battery_id})
    if not battery:
        raise HTTPException(status_code=404, detail=f"Battery {battery_id} not found")
    reading = repository.find_one("sensor_readings", {"battery_id": battery_id}, sort={"timestamp": -1})
    prediction = repository.find_one("predictions", {"battery_id": battery_id}, sort={"timestamp": -1})
    faults = repository.find("fault_logs", {"battery_id": battery_id}, sort={"detected_at": -1}, limit=10)
    maintenance = repository.find("maintenance_records", {"battery_id": battery_id},
                                  sort={"created_at": -1}, limit=5)
    return ok({
        "battery": _clean(battery),
        "latest_reading": reading,
        "latest_prediction": prediction,
        "recent_faults": faults,
        "maintenance_history": maintenance,
    })


@router.get("/{battery_id}/history")
def battery_history(battery_id: str, limit: int = Query(120, ge=1, le=2000)) -> dict[str, Any]:
    readings = repository.find("sensor_readings", {"battery_id": battery_id},
                               sort={"timestamp": -1}, limit=limit)
    return ok(list(reversed(readings)), {"total": len(readings)})
