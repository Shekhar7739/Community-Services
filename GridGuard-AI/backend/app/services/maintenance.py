"""Maintenance recommendation engine driven by live conditions and ML output."""
from __future__ import annotations

from typing import Any

from app.database.repository import utc_now


def build_recommendation(battery: dict[str, Any], prediction: dict[str, Any],
                         faults: list[dict[str, Any]]) -> dict[str, Any]:
    condition = str(prediction.get("condition") or battery.get("status") or "healthy")
    temperature = float(battery.get("temperature") or 0.0)
    rul = int(prediction.get("rul_days") or battery.get("predicted_rul_days") or 0)
    soh = float(prediction.get("predicted_soh") or battery.get("soh") or 0.0)
    categories = {fault["category"] for fault in faults}

    priority = prediction.get("maintenance_priority", "Low")
    if condition == "critical":
        priority = "Immediate"
    elif "sensor_anomaly" in categories:
        priority = "High"

    actions: list[str] = []
    if "battery_overheating" in categories or temperature >= 38.0:
        actions.append("Inspect cooling system, airflow and cell temperature variation")
    if "overvoltage" in categories or "undervoltage" in categories:
        actions.append("Verify charger/BMS voltage regulation and cell balancing")
    if "overcurrent" in categories:
        actions.append("Inspect breakers, cabling and inverter load profile")
    if "sensor_anomaly" in categories:
        actions.append("Calibrate and cross-check suspect sensor channels")
    if "rapid_battery_degradation" in categories or soh < 78.0:
        actions.append("Run reference capacity test and review cycling depth")
    if "unexpected_capacity_loss" in categories:
        actions.append("Perform cell-level capacity and impedance test")
    if not actions:
        actions.append("Continue routine monitoring and scheduled visual inspection")

    timeline = {
        "Immediate": "Within 24 hours",
        "High": "Within 7 days",
        "Medium": "Within 30 days",
        "Low": "Next scheduled service window",
    }.get(str(priority), "Next scheduled service window")

    if rul < 180:
        actions.append("Prepare replacement plan; RUL estimate is below 6 months")

    return {
        "record_id": f"MNT-{battery['battery_id']}-{int(__import__('time').time())}",
        "battery_id": battery["battery_id"],
        "created_at": utc_now(),
        "health_condition": condition.capitalize(),
        "predicted_soh": round(soh, 2),
        "temperature_c": round(temperature, 2),
        "estimated_rul_days": rul,
        "rul_is_approximation": True,
        "degradation_level": prediction.get("degradation_level", 0.0),
        "maintenance_priority": priority,
        "recommended_action": "; ".join(actions),
        "suggested_timeline": timeline,
        "active_faults": sorted(categories),
        "rationale": (
            f"Model classifies the unit as {condition}; predicted SOH {soh:.1f}% and "
            f"RUL ≈ {rul} days. {len(faults)} active rule/ML fault(s) contributed."
        ),
        "status": "open",
    }
