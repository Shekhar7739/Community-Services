"""Deterministic battery fleet definition and seeding."""
from __future__ import annotations

import hashlib
import math
from datetime import date, timedelta
from typing import Any

from app.config import demo_credentials
from app.database.repository import repository, utc_now

# Unit index, model, site, nominal capacity (kWh), nominal voltage (V),
# initial SOH (%), initial SOC (%), cycles, operating hours, behaviour profile.
FLEET_DEFINITION: list[tuple[str, str, str, float, float, float, float, int, int, str]] = [
    ("ESS-001", "LFP 48V Rack", "North Substation", 220.0, 51.2, 96.2, 78.0, 312, 9820, "healthy"),
    ("ESS-002", "LFP 48V Rack", "North Substation", 220.0, 51.2, 93.4, 64.0, 468, 13440, "healthy"),
    ("ESS-003", "NMC 96V Cabinet", "Riverside Depot", 360.0, 96.0, 81.6, 52.0, 1120, 28100, "warning"),
    ("ESS-004", "NMC 96V Cabinet", "Riverside Depot", 360.0, 96.0, 74.8, 41.0, 1380, 32900, "warning"),
    ("ESS-005", "LFP 48V Rack", "Central Plaza", 220.0, 51.2, 97.1, 88.0, 205, 6900, "healthy"),
    ("ESS-006", "LFP 48V Rack", "Central Plaza", 220.0, 51.2, 90.8, 71.0, 690, 17800, "healthy"),
    ("ESS-007", "NMC 96V Cabinet", "Hilltop Microgrid", 360.0, 96.0, 58.3, 35.0, 2010, 46200, "critical"),
    ("ESS-008", "LFP 48V Rack", "Hilltop Microgrid", 220.0, 51.2, 88.5, 59.0, 820, 21100, "healthy"),
    ("ESS-009", "LFP 48V Rack", "Market District", 220.0, 51.2, 84.2, 47.0, 970, 24600, "warning"),
    ("ESS-010", "NMC 96V Cabinet", "Market District", 360.0, 96.0, 95.0, 82.0, 380, 10700, "healthy"),
    ("ESS-011", "LFP 48V Rack", "Portside Facility", 220.0, 51.2, 67.4, 29.0, 1610, 38700, "critical"),
    ("ESS-012", "NMC 96V Cabinet", "Portside Facility", 360.0, 96.0, 91.7, 74.0, 540, 14900, "healthy"),
]

PROFILE_BASE_TEMPERATURE = {"healthy": 29.5, "warning": 37.0, "critical": 44.0}


def hash_password(password: str, salt: bytes | None = None) -> str:
    """PBKDF2-HMAC-SHA256 password hash (stdlib only, no plaintext storage)."""
    salt = salt or b"gridguard-demo-salt"
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 210_000)
    return f"pbkdf2_sha256$210000${salt.hex()}${digest.hex()}"


def seeded_installation_date(index: int) -> str:
    start = date(2021, 3, 1)
    return (start + timedelta(days=index * 83)).isoformat()


def initial_telemetry(soh: float, soc: float, profile: str, nominal_voltage: float) -> dict[str, float]:
    temperature = PROFILE_BASE_TEMPERATURE[profile]
    voltage_factor = 0.94 + 0.10 * (soc / 100.0)
    current = -8.5 if profile == "critical" else (-4.0 if soc < 60 else 3.2)
    return {
        "temperature": round(temperature, 2),
        "voltage": round(nominal_voltage * voltage_factor, 2),
        "current": round(current, 2),
        "soc": soc,
        "soh": soh,
    }


def battery_document(index: int, definition: tuple[str, str, str, float, float, float, float, int, int, str]) -> dict[str, Any]:
    battery_id, battery_type, site, capacity, nominal_voltage, soh, soc, cycles, hours, profile = definition
    telemetry = initial_telemetry(soh, soc, profile, nominal_voltage)
    rul_days = max(90, int((soh - 55.0) * 78 - cycles * 0.22))
    return {
        "battery_id": battery_id,
        "battery_type": battery_type,
        "site": site,
        "installation_date": seeded_installation_date(index),
        "nominal_capacity_kwh": capacity,
        "nominal_voltage_v": nominal_voltage,
        "capacity_kwh": round(capacity * soh / 100.0, 2),
        "energy_stored_kwh": round(capacity * soh / 100.0 * soc / 100.0, 2),
        "temperature": telemetry["temperature"],
        "voltage": telemetry["voltage"],
        "current": telemetry["current"],
        "soc": telemetry["soc"],
        "soh": telemetry["soh"],
        "charging_cycles": cycles,
        "operating_hours": hours,
        "status": profile,
        "maintenance_status": "overdue" if profile == "critical" else ("scheduled" if profile == "warning" else "ok"),
        "predicted_rul_days": rul_days,
        "last_update": utc_now(),
        "fleet_index": index,
    }


def seed_database(force: bool = False) -> None:
    """Insert demo users and battery units once (idempotent by default)."""
    credentials = demo_credentials()
    if repository.count_documents("users") == 0 or force:
        if force:
            repository.delete_many("users", {})
        repository.insert_one(
            "users",
            {
                "username": credentials["username"],
                "password_hash": hash_password(credentials["password"]),
                "role": "administrator",
                "created_at": utc_now(),
            },
        )

    if repository.count_documents("battery_units") == 0 or force:
        if force:
            repository.delete_many("battery_units", {})
        documents = [
            battery_document(index, definition)
            for index, definition in enumerate(FLEET_DEFINITION)
        ]
        repository.insert_many("battery_units", documents)


def estimate_rul_days(soh: float, cycles: int, temperature: float) -> int:
    """Physics-informed heuristic used before the first ML prediction."""
    thermal_penalty = max(0.0, temperature - 32.0) * 6.5
    return int(max(45, (soh - 55.0) * 82.0 - cycles * 0.18 - thermal_penalty))


def clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def safe_ratio(numerator: float, denominator: float) -> float:
    return 0.0 if not denominator else numerator / denominator


def geometric_mean(values: list[float]) -> float:
    if not values:
        return 0.0
    return math.exp(sum(math.log(max(value, 1e-9)) for value in values) / len(values))
