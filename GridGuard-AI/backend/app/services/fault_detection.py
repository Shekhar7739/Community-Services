"""Configurable threshold rules combined with ML anomaly outputs."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from app.database.repository import utc_now
from app.ml.inference import prediction_service


@dataclass(frozen=True)
class Thresholds:
    temperature_warning_c: float = 38.0
    temperature_critical_c: float = 45.0
    voltage_high_warning_ratio: float = 1.055
    voltage_high_critical_ratio: float = 1.10
    voltage_low_warning_ratio: float = 0.93
    voltage_low_critical_ratio: float = 0.87
    current_warning_c_rate: float = 1.5
    current_critical_c_rate: float = 2.1
    soc_low_warning_pct: float = 20.0
    soc_high_warning_pct: float = 98.0
    soh_warning_pct: float = 78.0
    soh_critical_pct: float = 65.0
    degradation_warning_pct: float = 0.055
    degradation_critical_pct: float = 0.10
    temperature_jump_c: float = 3.2
    anomaly_score_threshold: float = -1.6


THRESHOLDS = Thresholds()


def nominal_current(reading: dict[str, Any]) -> float:
    capacity = float(reading.get("nominal_capacity_kwh") or 220.0)
    voltage = float(reading.get("nominal_voltage_v") or 51.2)
    return max(capacity * 1000.0 / voltage / 20.0, 1.0)


def _fault(battery_id: str, category: str, severity: str, values: dict[str, Any],
           cause: str, action: str, source: str) -> dict[str, Any]:
    return {
        "fault_id": f"FLT-{battery_id}-{category.upper().replace(' ', '-')}",
        "battery_id": battery_id,
        "category": category,
        "severity": severity,
        "detected_at": utc_now(),
        "sensor_values": values,
        "possible_cause": cause,
        "recommended_action": action,
        "source": source,
    }


def detect_faults(reading: dict[str, Any], history: list[dict[str, Any]] | None = None,
                  prediction: dict[str, Any] | None = None,
                  thresholds: Thresholds = THRESHOLDS) -> list[dict[str, Any]]:
    """Return all active faults for one sensor reading."""
    battery_id = str(reading.get("battery_id", "UNKNOWN"))
    temperature = float(reading.get("temperature") or 0.0)
    voltage = float(reading.get("voltage") or 0.0)
    current = float(reading.get("current") or 0.0)
    soc = float(reading.get("soc") or 0.0)
    soh = float(reading.get("soh") or 0.0)
    nominal_v = float(reading.get("nominal_voltage_v") or 51.2)
    nominal_a = nominal_current(reading)
    capacity = float(reading.get("capacity_kwh") or 0.0)
    nominal_capacity = float(reading.get("nominal_capacity_kwh") or 220.0)
    faults: list[dict[str, Any]] = []

    if temperature >= thresholds.temperature_critical_c:
        faults.append(_fault(battery_id, "battery_overheating", "critical",
                             {"temperature_c": temperature},
                             "Cooling system degradation, blocked airflow or sustained high C-rate.",
                             "Stop charging immediately, inspect cooling loop and cell temperature spread.", "threshold"))
    elif temperature >= thresholds.temperature_warning_c:
        faults.append(_fault(battery_id, "battery_overheating", "warning",
                             {"temperature_c": temperature},
                             "Elevated ambient temperature or increasing internal resistance.",
                             "Inspect cooling fans, filters and thermal paste; review load schedule.", "threshold"))

    if voltage >= nominal_v * thresholds.voltage_high_critical_ratio:
        faults.append(_fault(battery_id, "overvoltage", "critical", {"voltage_v": voltage, "nominal_v": nominal_v},
                             "Charger regulation fault or cell imbalance.",
                             "Disconnect charger and verify BMS voltage regulation before restart.", "threshold"))
    elif voltage >= nominal_v * thresholds.voltage_high_warning_ratio:
        faults.append(_fault(battery_id, "overvoltage", "warning", {"voltage_v": voltage, "nominal_v": nominal_v},
                             "Charge controller drift near end of charge.",
                             "Calibrate charger setpoint and inspect cell balancing.", "threshold"))

    if voltage <= nominal_v * thresholds.voltage_low_critical_ratio:
        faults.append(_fault(battery_id, "undervoltage", "critical", {"voltage_v": voltage, "nominal_v": nominal_v},
                             "Deep discharge, failing cell group or loose DC connection.",
                             "Isolate the unit and perform a cell-level voltage test.", "threshold"))
    elif voltage <= nominal_v * thresholds.voltage_low_warning_ratio:
        faults.append(_fault(battery_id, "undervoltage", "warning", {"voltage_v": voltage, "nominal_v": nominal_v},
                             "Load exceeds available capacity or SOC estimate is optimistic.",
                             "Reduce load and re-calibrate SOC through a controlled full cycle.", "threshold"))

    if abs(current) >= nominal_a * thresholds.current_critical_c_rate:
        faults.append(_fault(battery_id, "overcurrent", "critical", {"current_a": current, "nominal_a": round(nominal_a, 2)},
                             "Short circuit, inverter inrush or load surge.",
                             "Trip the DC breaker and inspect cables, fuses and inverter.", "threshold"))
    elif abs(current) >= nominal_a * thresholds.current_warning_c_rate:
        faults.append(_fault(battery_id, "overcurrent", "warning", {"current_a": current, "nominal_a": round(nominal_a, 2)},
                             "Sustained peak load beyond design envelope.",
                             "Redistribute load across the fleet and check breaker settings.", "threshold"))

    if soc <= thresholds.soc_low_warning_pct:
        faults.append(_fault(battery_id, "low_state_of_charge", "warning", {"soc_pct": soc},
                             "Load demand exceeds charge schedule.",
                             "Reschedule charging during off-peak hours and verify SOC sensor.", "threshold"))
    elif soc >= thresholds.soc_high_warning_pct:
        faults.append(_fault(battery_id, "abnormal_charging", "warning", {"soc_pct": soc, "current_a": current},
                             "Charging continues after full charge; possible overcharge condition.",
                             "Verify charge termination logic and cell balancing.", "threshold"))

    if soh <= thresholds.soh_critical_pct:
        faults.append(_fault(battery_id, "rapid_battery_degradation", "critical", {"soh_pct": soh},
                             "Accelerated aging from thermal stress or deep cycling.",
                             "Plan replacement and audit operating temperature history.", "threshold"))
    elif soh <= thresholds.soh_warning_pct:
        faults.append(_fault(battery_id, "rapid_battery_degradation", "warning", {"soh_pct": soh},
                             "Normal aging approaching end-of-life threshold.",
                             "Schedule capacity test and review cycling strategy.", "threshold"))

    if nominal_capacity > 0 and capacity <= nominal_capacity * 0.80:
        faults.append(_fault(battery_id, "unexpected_capacity_loss", "warning",
                             {"capacity_kwh": capacity, "nominal_capacity_kwh": nominal_capacity},
                             "Cell imbalance or loss of active material.",
                             "Perform reference performance test and compare cell groups.", "threshold"))

    if history and len(history) >= 1:
        previous = float((history[-1] or {}).get("temperature") or temperature)
        jump = abs(temperature - previous)
        if jump >= thresholds.temperature_jump_c:
            faults.append(_fault(battery_id, "sensor_anomaly", "warning",
                                 {"temperature_c": temperature, "delta_c": round(jump, 2)},
                                 "Implausible step change suggests sensor fault or telemetry corruption.",
                                 "Inspect temperature probe wiring and validate redundant sensor.", "rate-check"))

    prediction = prediction or {}
    if float(prediction.get("degradation_level") or 0) >= thresholds.degradation_critical_pct * 100:
        faults.append(_fault(battery_id, "rapid_battery_degradation", "critical",
                             {"predicted_degradation_pct": prediction.get("degradation_level")},
                             "ML model predicts accelerated degradation.",
                             "Prioritise inspection and restrict deep discharge cycles.", "ml"))
    if float(prediction.get("anomaly_score") or 0) <= thresholds.anomaly_score_threshold:
        faults.append(_fault(battery_id, "sensor_anomaly", "warning",
                             {"anomaly_score": prediction.get("anomaly_score")},
                             "Isolation Forest flagged an out-of-distribution telemetry pattern.",
                             "Cross-check all sensors and review recent operating events.", "ml"))

    # Keep the most severe entry per category.
    severity_rank = {"critical": 2, "warning": 1}
    unique: dict[str, dict[str, Any]] = {}
    for fault in faults:
        existing = unique.get(fault["category"])
        if existing is None or severity_rank[fault["severity"]] > severity_rank[existing["severity"]]:
            unique[fault["category"]] = fault
    return list(unique.values())


def severity_of(status: str) -> str:
    return "critical" if status == "critical" else ("warning" if status == "warning" else "info")


def sensor_validation(reading: dict[str, Any]) -> dict[str, Any]:
    """Validate a sensor frame before persistence."""
    errors: list[str] = []
    for key, low, high in (
        ("temperature", -40.0, 120.0),
        ("voltage", 0.0, 1000.0),
        ("current", -2000.0, 2000.0),
        ("soc", 0.0, 100.0),
        ("soh", 0.0, 100.0),
    ):
        value = reading.get(key)
        if value is None or not isinstance(value, (int, float)):
            errors.append(f"{key} missing or non-numeric")
        elif not (low <= float(value) <= high):
            errors.append(f"{key} out of physical range [{low}, {high}]")
    return {"valid": not errors, "errors": errors}


def predict_for_reading(reading: dict[str, Any], history: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return prediction_service.predict(reading, history)
