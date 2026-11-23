"""Reproducible, physics-informed synthetic battery telemetry dataset.

The generator intentionally encodes realistic relationships:

* internal resistance grows as SOH falls, increasing voltage sag;
* heat rises with |current|, ambient temperature and aging;
* degradation accelerates at high temperature, deep discharge and high C-rate;
* remaining useful life is derived from the observed degradation rate;
* injected fault episodes produce measurable, label-consistent anomalies.

The generated data is a DEMONSTRATION dataset, not field measurements.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from app.config import DATA_DIR, settings

DATASET_PATH = DATA_DIR / "battery_telemetry_synthetic.csv"
SAMPLE_PATH = DATA_DIR / "battery_telemetry_sample.csv"

FAULT_TYPES = (
    "none",
    "overheating",
    "overvoltage",
    "undervoltage",
    "overcurrent",
    "abnormal_charging",
    "rapid_degradation",
    "capacity_loss",
    "sensor_anomaly",
)


def _fault_type(temperature: float, voltage: float, nominal_voltage: float,
                current: float, nominal_current: float, degradation: float,
                soh: float, rng: np.random.Generator) -> str:
    if temperature > 46:
        return "overheating"
    if voltage > nominal_voltage * 1.09:
        return "overvoltage"
    if voltage < nominal_voltage * 0.88:
        return "undervoltage"
    if abs(current) > nominal_current * 2.0:
        return "overcurrent"
    if degradation > 0.09:
        return "rapid_degradation"
    if soh < 68:
        return "capacity_loss"
    if current < 0 and abs(current) > nominal_current * 1.35:
        return "abnormal_charging"
    if rng.random() < 0.004:
        return "sensor_anomaly"
    return "none"


def _condition(temperature: float, voltage: float, nominal_voltage: float,
               current: float, nominal_current: float, soh: float,
               degradation: float) -> str:
    if (temperature >= 45.0 or soh <= 65.0
            or voltage >= nominal_voltage * 1.10
            or voltage <= nominal_voltage * 0.87
            or abs(current) >= nominal_current * 2.1
            or degradation >= 0.10):
        return "critical"
    if (temperature >= 37.0 or soh <= 78.0
            or voltage >= nominal_voltage * 1.055
            or voltage <= nominal_voltage * 0.93
            or abs(current) >= nominal_current * 1.5
            or degradation >= 0.055):
        return "warning"
    return "healthy"


def generate_dataset(
    n_units: int = 24,
    steps_per_unit: int = 270,
    seed: int | None = None,
    start: str = "2024-01-01",
) -> pd.DataFrame:
    """Generate a reproducible telemetry dataset (default: 6,480 records)."""
    rng = np.random.default_rng(seed if seed is not None else settings.simulation_seed)
    rows: list[dict[str, object]] = []
    base_timestamp = pd.Timestamp(start)

    for unit in range(n_units):
        battery_id = f"BAT-{unit + 1:03d}"
        capacity_kwh = float(rng.choice([180.0, 220.0, 260.0, 360.0]))
        nominal_voltage = float(rng.choice([48.0, 51.2, 96.0]))
        nominal_current = capacity_kwh * 1000.0 / nominal_voltage / 20.0
        stress = float(rng.uniform(0.55, 1.75))
        ambient = float(rng.uniform(23.0, 31.0))

        soh = float(rng.uniform(74.0, 99.5)) if unit % 5 else float(rng.uniform(58.0, 72.0))
        soc = float(rng.uniform(28.0, 92.0))
        cycles = int(rng.integers(80, 1500))
        operating_hours = float(rng.uniform(2500, 42000))
        temperature = ambient + float(rng.normal(0, 1.2))

        # Fault episodes are contiguous in time, as in real equipment.
        fault_window = None
        if steps_per_unit > 120 and (unit % 3 == 0 or unit % 7 == 0):
            fault_window = (
                int(rng.integers(40, steps_per_unit - 60)),
                int(rng.integers(12, 34)),
            )
        rapid_window = None
        if steps_per_unit > 100 and unit % 4 == 0:
            rapid_window = (
                int(rng.integers(30, steps_per_unit - 50)),
                int(rng.integers(8, 18)),
            )

        for step in range(steps_per_unit):
            in_fault = fault_window is not None and fault_window[0] <= step < fault_window[0] + fault_window[1]
            in_rapid = rapid_window is not None and rapid_window[0] <= step < rapid_window[0] + rapid_window[1]

            # Load profile: daily cycle with stochastic variation.
            daily_phase = 2.0 * np.pi * step / 24.0
            load = 0.48 + 0.34 * np.sin(daily_phase) + float(rng.normal(0, 0.09))
            load = float(np.clip(load, 0.05, 1.0))
            charging = load < 0.34 or soc < 25.0
            c_rate = load * (1.95 if in_fault else 1.0) * stress
            current = (-1.0 if charging else 1.0) * nominal_current * c_rate

            # Heat balance: ambient + I^2R loss + aging contribution.
            resistance_factor = 1.0 + max(0.0, 100.0 - soh) / 55.0
            heat_target = (
                ambient
                + 7.5 * (abs(current) / nominal_current) ** 2 * resistance_factor
                + max(0.0, 85.0 - soh) * 0.11
                + (13.0 if in_fault else 0.0)
            )
            temperature += 0.11 * (heat_target - temperature) + float(rng.normal(0, 0.45))

            # Voltage: OCV curve, IR sag and injected excursions.
            ocv = nominal_voltage * (0.925 + 0.105 * soc / 100.0)
            voltage = ocv - 0.9 * resistance_factor * (current / nominal_current) + float(rng.normal(0, 0.16))
            if in_fault:
                voltage += nominal_voltage * (0.075 if unit % 2 else -0.085)

            # SOC integration (approx. one snapshot = one hour).
            soc = float(np.clip(soc + (-1 if charging else 1) * c_rate * 3.1 + float(rng.normal(0, 0.35)), 8.0, 99.0))

            # Throughput and cycle accumulation.
            cycles += int(abs(current) / max(nominal_current, 1e-6) / 2.0)
            operating_hours += 1.0

            # Physics-informed degradation per snapshot.
            arrhenius = 0.0065 * np.exp(0.05 * max(0.0, temperature - 25.0))
            deep_discharge = 0.012 if soc < 25.0 else 0.0
            high_current = 0.010 * max(0.0, abs(current) / nominal_current - 1.0) ** 1.6
            degradation = (arrhenius + deep_discharge + high_current + 0.006 * stress / 100.0)
            if in_rapid:
                degradation *= 2.8
            # Extreme fault spikes are represented by the classifier/anomaly
            # detector; the regression target stays in a physically meaningful range.
            degradation = float(np.clip(degradation, 0.002, 0.08))
            soh = float(np.clip(soh - degradation, 35.0, 100.0))

            capacity = capacity_kwh * soh / 100.0
            rul = float(np.clip((soh - 70.0) / max(degradation, 1e-5), 0.0, 1600.0))
            if soh <= 70.0:
                rul = 0.0

            fault = _fault_type(temperature, voltage, nominal_voltage, current,
                                nominal_current, degradation, soh, rng)
            condition = _condition(temperature, voltage, nominal_voltage, current,
                                   nominal_current, soh, degradation)

            timestamp = base_timestamp + pd.Timedelta(hours=unit * steps_per_unit + step)
            rows.append({
                "battery_id": battery_id,
                "timestamp": timestamp.isoformat(),
                "temperature": round(temperature, 3),
                "voltage": round(voltage, 3),
                "current": round(current, 3),
                "state_of_charge": round(soc, 3),
                "state_of_health": round(soh, 3),
                "charging_cycles": cycles,
                "operating_hours": round(operating_hours, 1),
                "capacity": round(capacity, 3),
                "degradation_rate": round(degradation, 6),
                "fault_type": fault,
                "remaining_useful_life": round(rul, 2),
                "condition": condition,
                "_nominal_voltage": nominal_voltage,
                "_nominal_current": nominal_current,
            })

    dataframe = pd.DataFrame(rows)

    # Introduce sparse, realistic sensor dropouts. Preprocessing imputes these.
    dropout_rng = np.random.default_rng(seed if seed is not None else settings.simulation_seed)
    for column, probability in (("temperature", 0.006), ("current", 0.004), ("voltage", 0.002)):
        mask = dropout_rng.random(len(dataframe)) < probability
        dataframe.loc[mask, column] = np.nan

    return dataframe


def add_lag_features(dataframe: pd.DataFrame, lags: tuple[int, ...] = (1, 3, 6)) -> pd.DataFrame:
    """Add per-unit lagged sensor values (temporal window, no label leakage)."""
    frame = dataframe.copy().sort_values(["battery_id", "timestamp"])
    sensor_columns = ["temperature", "voltage", "current", "state_of_charge", "state_of_health"]
    for column in sensor_columns:
        for lag in lags:
            frame[f"{column}_lag{lag}"] = frame.groupby("battery_id")[column].shift(lag)
    # First rows of each unit cannot provide a full window.
    frame = frame.dropna(subset=[f"{column}_lag{lags[-1]}" for column in sensor_columns]).copy()
    return frame.reset_index(drop=True)


def save_dataset(dataframe: pd.DataFrame, path: Path | None = None) -> Path:
    target = path or DATASET_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    exported = dataframe.drop(columns=[col for col in dataframe.columns if col.startswith("_")])
    exported.to_csv(target, index=False)
    return target


def load_dataset(path: Path | None = None) -> pd.DataFrame:
    return pd.read_csv(path or DATASET_PATH)


def generate_and_save(force: bool = False) -> Path:
    if DATASET_PATH.exists() and not force:
        return DATASET_PATH
    dataframe = generate_dataset()
    path = save_dataset(dataframe)
    save_dataset(dataframe.head(240), SAMPLE_PATH)
    return path


if __name__ == "__main__":
    path = generate_and_save(force=True)
    print(f"Generated {len(pd.read_csv(path))} records at {path}")
