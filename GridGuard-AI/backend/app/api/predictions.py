"""AI prediction API."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.api.deps import ok
from app.database.repository import repository, utc_now
from app.iot.simulator import simulator
from app.ml.inference import prediction_service
from app.services.fault_detection import detect_faults
from app.services.maintenance import build_recommendation

router = APIRouter(prefix="/predictions", tags=["predictions"])


class AnalyzeRequest(BaseModel):
    battery_id: str = Field(..., min_length=3, max_length=40)
    temperature: float | None = Field(None, ge=-40, le=120)
    voltage: float | None = Field(None, ge=0, le=1000)
    current: float | None = Field(None, ge=-2000, le=2000)
    soc: float | None = Field(None, ge=0, le=100)
    use_live: bool = True


def _latest_reading(battery_id: str) -> dict[str, Any] | None:
    return repository.find_one("sensor_readings", {"battery_id": battery_id}, sort={"timestamp": -1})


@router.get("")
def list_predictions() -> dict[str, Any]:
    latest: dict[str, dict[str, Any]] = {}
    for record in repository.find("predictions", sort={"timestamp": 1}):
        latest[record["battery_id"]] = record
    results = []
    for battery in repository.find("battery_units", sort={"fleet_index": 1}):
        record = latest.get(battery["battery_id"])
        if record:
            results.append(record)
        else:
            results.append({
                "battery_id": battery["battery_id"],
                "predicted_soh": battery.get("soh"),
                "rul_days": battery.get("predicted_rul_days"),
                "risk_category": str(battery.get("status", "healthy")).capitalize(),
                "maintenance_priority": "Low",
                "model_source": "awaiting first inference",
                "timestamp": battery.get("last_update"),
            })
    return ok(results, {"count": len(results)})


@router.get("/{battery_id}")
def battery_predictions(battery_id: str, limit: int = 60) -> dict[str, Any]:
    records = repository.find("predictions", {"battery_id": battery_id},
                              sort={"timestamp": -1}, limit=limit)
    return ok(records, {"count": len(records)})


@router.post("/analyze")
def analyze(payload: AnalyzeRequest) -> dict[str, Any]:
    battery = repository.find_one("battery_units", {"battery_id": payload.battery_id})
    if not battery:
        raise HTTPException(status_code=404, detail="Battery not found")

    reading = _latest_reading(payload.battery_id) if payload.use_live else None
    if not reading:
        reading = {
            "battery_id": payload.battery_id,
            "temperature": battery["temperature"],
            "voltage": battery["voltage"],
            "current": battery["current"],
            "soc": battery["soc"],
            "soh": battery["soh"],
            "charging_cycles": battery["charging_cycles"],
            "operating_hours": battery["operating_hours"],
        }
    reading = dict(reading)
    for field in ("temperature", "voltage", "current", "soc"):
        value = getattr(payload, field)
        if value is not None:
            reading[field] = value
    reading.update({
        "nominal_voltage_v": battery["nominal_voltage_v"],
        "nominal_capacity_kwh": battery["nominal_capacity_kwh"],
        "soh": reading.get("soh", battery["soh"]),
    })

    state = simulator.states.get(payload.battery_id)
    history = list(state.history) if state else []
    prediction = prediction_service.predict(reading, history)
    faults = detect_faults(reading, history, prediction)
    recommendation = build_recommendation({**reading, "status": prediction["condition"]}, prediction, faults)
    record = {
        "prediction_id": f"PRD-MANUAL-{payload.battery_id}-{int(__import__('time').time() * 1000)}",
        "battery_id": payload.battery_id,
        "timestamp": utc_now(),
        "features": {
            "temperature": reading["temperature"], "voltage": reading["voltage"],
            "current": reading["current"], "state_of_charge": reading["soc"],
            "charging_cycles": reading.get("charging_cycles", battery["charging_cycles"]),
            "operating_hours": reading.get("operating_hours", battery["operating_hours"]),
            "historical_soh": reading["soh"],
        },
        **prediction,
        "trigger": "manual_analysis",
    }
    repository.insert_one("predictions", record)
    return ok({
        "prediction": record,
        "faults": faults,
        "maintenance": recommendation,
        "disclaimer": "RUL and SOH estimates are approximations from a model trained on synthetic data.",
    })
