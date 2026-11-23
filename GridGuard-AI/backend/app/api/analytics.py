"""Historical analytics and CSV reporting API."""
from __future__ import annotations

import csv
import io
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse

from app.api.deps import ok
from app.database.repository import repository

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _filtered_collection(collection: str, days: int | None, battery_id: str | None,
                         timestamp_field: str, limit: int = 5000) -> list[dict[str, Any]]:
    query: dict[str, Any] = {}
    if battery_id:
        query["battery_id"] = battery_id
    if days:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        query[timestamp_field] = {"$gte": cutoff}
    return repository.find(collection, query, sort={timestamp_field: -1}, limit=limit)


def _series(readings: list[dict[str, Any]], field: str) -> list[dict[str, Any]]:
    return [{
        "timestamp": reading.get("timestamp"),
        "battery_id": reading.get("battery_id"),
        "value": reading.get(field),
    } for reading in reversed(readings) if reading.get(field) is not None]


@router.get("")
def analytics(
    days: int | None = Query(None, ge=1, le=365),
    battery_id: str | None = None,
) -> dict[str, Any]:
    readings = _filtered_collection("sensor_readings", days, battery_id, "timestamp")
    predictions = _filtered_collection("predictions", days, battery_id, "timestamp")
    faults = _filtered_collection("fault_logs", days, battery_id, "detected_at")
    maintenance = _filtered_collection("maintenance_records", days, battery_id, "created_at")
    alerts = _filtered_collection("alerts", days, battery_id, "created_at")

    fault_frequency = Counter(fault.get("category") for fault in faults)
    monthly: dict[str, dict[str, float]] = defaultdict(lambda: {"readings": 0, "faults": 0, "avg_temperature": 0.0, "temp_count": 0})
    for reading in readings:
        month = str(reading.get("timestamp", ""))[:7]
        monthly[month]["readings"] += 1
        monthly[month]["avg_temperature"] += float(reading.get("temperature") or 0)
        monthly[month]["temp_count"] += 1
    for fault in faults:
        month = str(fault.get("detected_at", ""))[:7]
        monthly[month]["faults"] += 1
    monthly_report = []
    for month, values in sorted(monthly.items()):
        count = max(values["temp_count"], 1)
        monthly_report.append({
            "month": month,
            "readings": int(values["readings"]),
            "faults": int(values["faults"]),
            "avg_temperature": round(values["avg_temperature"] / count, 2),
        })

    degradation_trends: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for prediction in reversed(predictions):
        degradation_trends[prediction["battery_id"]].append({
            "timestamp": prediction.get("timestamp"),
            "predicted_soh": prediction.get("predicted_soh"),
            "degradation": prediction.get("degradation_level"),
            "rul_days": prediction.get("rul_days"),
        })

    energy_totals: dict[str, float] = defaultdict(float)
    for reading in readings:
        energy_totals[reading.get("battery_id", "unknown")] += float(reading.get("energy_kwh") or 0)

    return ok({
        "filters": {"days": days, "battery_id": battery_id},
        "temperature_history": _series(readings, "temperature"),
        "voltage_history": _series(readings, "voltage"),
        "current_history": _series(readings, "current"),
        "degradation_trends": dict(degradation_trends),
        "energy_performance": [
            {"battery_id": key, "energy_kwh": round(value, 2)} for key, value in sorted(energy_totals.items())
        ],
        "fault_frequency": [{"name": key, "value": value} for key, value in fault_frequency.most_common()],
        "maintenance_history": maintenance,
        "alert_history": alerts,
        "monthly_report": monthly_report,
        "record_counts": {
            "sensor_readings": len(readings), "predictions": len(predictions),
            "faults": len(faults), "maintenance": len(maintenance),
        },
    })


@router.get("/export")
def export_csv(
    report: str = Query("readings", pattern="^(readings|faults|maintenance|predictions|monthly)$"),
    days: int | None = Query(None, ge=1, le=365),
    battery_id: str | None = None,
) -> StreamingResponse:
    collection, timestamp_field = {
        "readings": ("sensor_readings", "timestamp"),
        "faults": ("fault_logs", "detected_at"),
        "maintenance": ("maintenance_records", "created_at"),
        "predictions": ("predictions", "timestamp"),
        "monthly": ("sensor_readings", "timestamp"),
    }[report]
    documents = _filtered_collection(collection, days, battery_id, timestamp_field, limit=10000)
    if report == "monthly":
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for document in documents:
            grouped[str(document.get("timestamp", ""))[:7]].append(document)
        rows = []
        for month, group in sorted(grouped.items()):
            rows.append({
                "month": month,
                "readings": len(group),
                "avg_temperature": round(sum(float(r.get("temperature") or 0) for r in group) / len(group), 2),
                "avg_voltage": round(sum(float(r.get("voltage") or 0) for r in group) / len(group), 2),
                "total_energy_kwh": round(sum(float(r.get("energy_kwh") or 0) for r in group), 2),
            })
    else:
        rows = []
        for document in documents:
            rows.append({
                key: value for key, value in document.items()
                if isinstance(value, (str, int, float, bool)) or value is None
            })

    buffer = io.StringIO()
    fieldnames = sorted({key for row in rows for key in row}) or ["no_data"]
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="gridguard_{report}_report.csv"'},
    )
