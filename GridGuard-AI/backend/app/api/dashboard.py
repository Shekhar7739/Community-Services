"""Dashboard overview aggregation - all values derived from stored data."""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from fastapi import APIRouter

from app.api.deps import ok
from app.database.repository import repository
from app.iot.simulator import simulator

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


def _latest_predictions() -> dict[str, dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for prediction in repository.find("predictions", sort={"timestamp": 1}):
        latest[prediction["battery_id"]] = prediction
    return latest


@router.get("/overview")
def overview() -> dict[str, Any]:
    batteries = repository.find("battery_units", sort={"fleet_index": 1})
    latest_predictions = _latest_predictions()
    alerts = repository.find("alerts", sort={"created_at": -1}, limit=40)
    faults = repository.find("fault_logs", sort={"detected_at": -1}, limit=60)
    readings = repository.find("sensor_readings", sort={"timestamp": 1}, limit=600)
    maintenance = repository.find("maintenance_records", sort={"created_at": -1}, limit=400)

    statuses = Counter(battery.get("status", "healthy") for battery in batteries)
    health_values = [float(battery.get("soh") or 0) for battery in batteries]
    avg_health = sum(health_values) / len(health_values) if health_values else 0.0
    total_energy = sum(float(battery.get("energy_stored_kwh") or 0) for battery in batteries)
    recent_unit_ids = {reading["battery_id"] for reading in readings[-120:]}
    maintenance_units = {
        record["battery_id"] for record in maintenance
        if record.get("maintenance_priority") in ("High", "Immediate") and record.get("status") == "open"
    }

    # Time series grouped by timestamp bucket across the fleet.
    by_time: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for reading in readings:
        bucket = reading["timestamp"][:16]  # minute resolution
        by_time[bucket].append(reading)
    timeline = []
    for timestamp, group in sorted(by_time.items()):
        timeline.append({
            "timestamp": timestamp,
            "temperature": round(sum(float(r.get("temperature") or 0) for r in group) / len(group), 2),
            "voltage": round(sum(float(r.get("voltage") or 0) for r in group) / len(group), 2),
            "current": round(sum(float(r.get("current") or 0) for r in group) / len(group), 2),
            "power_kw": round(sum(float(r.get("power_kw") or 0) for r in group), 2),
            "energy_kwh": round(sum(float(r.get("energy_kwh") or 0) for r in group), 2),
        })

    degradation_chart = []
    for battery in batteries:
        prediction = latest_predictions.get(battery["battery_id"])
        degradation_chart.append({
            "battery_id": battery["battery_id"],
            "soh": round(float(battery.get("soh") or 0), 2),
            "predicted_soh": prediction.get("predicted_soh") if prediction else battery.get("soh"),
            "degradation": prediction.get("degradation_level", 0) if prediction else 0,
            "rul_days": prediction.get("rul_days", battery.get("predicted_rul_days", 0)) if prediction else battery.get("predicted_rul_days", 0),
            "status": battery.get("status"),
        })

    health_distribution = [
        {"name": "Healthy", "value": statuses.get("healthy", 0), "color": "#10B981"},
        {"name": "Warning", "value": statuses.get("warning", 0), "color": "#F59E0B"},
        {"name": "Critical", "value": statuses.get("critical", 0), "color": "#EF4444"},
    ]

    activity = []
    for alert in alerts[:8]:
        activity.append({
            "id": alert["alert_id"], "type": "alert", "time": alert["created_at"],
            "title": alert["title"], "battery_id": alert["battery_id"],
            "severity": alert["severity"],
        })
    for fault in faults[:8]:
        activity.append({
            "id": fault["fault_id"], "type": "fault", "time": fault["detected_at"],
            "title": fault["category"].replace("_", " ").title(),
            "battery_id": fault["battery_id"], "severity": fault["severity"],
        })
    for record in maintenance[:6]:
        activity.append({
            "id": record["record_id"], "type": "maintenance", "time": record["created_at"],
            "title": record["recommended_action"].split(";")[0],
            "battery_id": record["battery_id"], "severity": record["maintenance_priority"].lower(),
        })
    activity.sort(key=lambda item: item["time"], reverse=True)

    data = {
        "kpis": {
            "total_units": len(batteries),
            "active_units": len(recent_unit_ids),
            "healthy_units": statuses.get("healthy", 0),
            "warning_units": statuses.get("warning", 0),
            "critical_units": statuses.get("critical", 0),
            "average_health": round(avg_health, 2),
            "total_energy_stored_kwh": round(total_energy, 2),
            "predicted_maintenance": len(maintenance_units),
            "active_faults": repository.count_documents("alerts", {"resolved": False}),
        },
        "timeseries": timeline[-60:],
        "health_distribution": health_distribution,
        "degradation": degradation_chart,
        "recent_alerts": alerts[:8],
        "activity": activity[:12],
        "simulator": simulator.status(),
        "database": repository.stats(),
    }
    return ok(data)


@router.get("/summary")
def summary() -> dict[str, Any]:
    """Compact payload for the monitoring page header."""
    batteries = repository.find("battery_units", sort={"fleet_index": 1})
    return ok({
        "units": len(batteries),
        "statuses": dict(Counter(battery.get("status") for battery in batteries)),
        "last_update": max((battery.get("last_update", "") for battery in batteries), default=None),
    })
