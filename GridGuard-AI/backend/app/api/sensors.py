"""Sensor telemetry API."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.api.deps import ok
from app.database.repository import repository
from app.iot.simulator import simulator
from app.services.fault_detection import sensor_validation

router = APIRouter(prefix="/sensors", tags=["sensors"])


def _latest_readings() -> list[dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for reading in repository.find("sensor_readings", sort={"timestamp": 1}):
        latest[reading["battery_id"]] = reading
    batteries = repository.find("battery_units", sort={"fleet_index": 1})
    result = []
    for battery in batteries:
        reading = dict(latest.get(battery["battery_id"], {}))
        reading.setdefault("battery_id", battery["battery_id"])
        reading.setdefault("temperature", battery.get("temperature"))
        reading.setdefault("voltage", battery.get("voltage"))
        reading.setdefault("current", battery.get("current"))
        reading.setdefault("soc", battery.get("soc"))
        reading.setdefault("soh", battery.get("soh"))
        reading.setdefault("timestamp", battery.get("last_update"))
        reading.setdefault("status", battery.get("status"))
        reading["connection_status"] = "connected" if reading.get("timestamp") else "unavailable"
        result.append(reading)
    return result


@router.get("/latest")
def latest(battery_id: str | None = None) -> dict[str, Any]:
    readings = _latest_readings()
    if battery_id:
        readings = [reading for reading in readings if reading["battery_id"] == battery_id]
        if not readings:
            raise HTTPException(status_code=404, detail="Battery not found")
    return ok(readings, {"count": len(readings)})


@router.get("/history/{battery_id}")
def history(battery_id: str, limit: int = Query(120, ge=1, le=2000),
            hours: int | None = Query(None, ge=1, le=720)) -> dict[str, Any]:
    query: dict[str, Any] = {"battery_id": battery_id}
    if hours:
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
        query["timestamp"] = {"$gte": cutoff}
    readings = repository.find("sensor_readings", query, sort={"timestamp": -1}, limit=limit)
    return ok(list(reversed(readings)), {"count": len(readings), "battery_id": battery_id})


@router.get("/status")
def status() -> dict[str, Any]:
    readings = _latest_readings()
    abnormal = [
        reading for reading in readings
        if reading.get("status") in ("warning", "critical")
    ]
    return ok({
        "simulator": simulator.status(),
        "connection_status": "connected" if any(r.get("timestamp") for r in readings) else "disconnected",
        "sensors_online": len([r for r in readings if r.get("timestamp")]),
        "abnormal_units": len(abnormal),
        "latest_timestamp": max((str(r.get("timestamp") or "") for r in readings), default=None),
    })


@router.post("/validate")
def validate(reading: dict[str, Any]) -> dict[str, Any]:
    return ok(sensor_validation(reading))
