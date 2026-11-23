"""Realistic IoT sensor simulator with per-unit physical state and edge loop."""
from __future__ import annotations

import asyncio
import logging
import math
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from app.config import settings
from app.database.repository import repository, utc_now
from app.edge.processor import edge_processor
from app.models.fleet import clamp, estimate_rul_days
from app.services.fault_detection import detect_faults, sensor_validation
from app.services.maintenance import build_recommendation
from app.websocket.manager import manager

logger = logging.getLogger(__name__)


@dataclass
class UnitState:
    battery_id: str
    nominal_capacity_kwh: float
    nominal_voltage_v: float
    soc: float
    soh: float
    temperature: float
    voltage: float
    current: float
    cycles: int
    hours: float
    phase: float
    stress: float
    ambient: float
    history: deque[dict[str, Any]] = field(default_factory=lambda: deque(maxlen=12))
    active_fault: str | None = None
    fault_remaining: int = 0
    fault_absence: dict[str, int] = field(default_factory=dict)


class SensorSimulator:
    """Generates, validates, analyses and streams telemetry frames."""

    FAULT_KINDS = ("overheating", "overvoltage", "undervoltage", "overcurrent", "sensor_drift")

    def __init__(self) -> None:
        self.rng = np.random.default_rng(settings.simulation_seed)
        self.states: dict[str, UnitState] = {}
        self.running = False
        self._task: asyncio.Task | None = None
        self._alert_cooldown: dict[str, float] = {}
        self.sequences: dict[str, int] = {}
        self._last_websocket_summary: float = 0.0

    # ------------------------------------------------------------------
    def initialize(self) -> None:
        batteries = repository.find("battery_units", sort={"fleet_index": 1})
        if not batteries:
            logger.warning("No battery units found; run seed first")
            return
        for index, battery in enumerate(batteries):
            battery_id = battery["battery_id"]
            if battery_id in self.states:
                continue
            status = battery.get("status", "healthy")
            self.states[battery_id] = UnitState(
                battery_id=battery_id,
                nominal_capacity_kwh=float(battery["nominal_capacity_kwh"]),
                nominal_voltage_v=float(battery["nominal_voltage_v"]),
                soc=float(battery["soc"]),
                soh=float(battery["soh"]),
                temperature=float(battery["temperature"]),
                voltage=float(battery["voltage"]),
                current=float(battery["current"]),
                cycles=int(battery["charging_cycles"]),
                hours=float(battery["operating_hours"]),
                phase=float(index * 0.7),
                stress={"healthy": 0.85, "warning": 1.25, "critical": 1.6}[status],
                ambient=float(self.rng.uniform(24.0, 29.0)),
            )
        logger.info("Simulator initialised for %d battery units", len(self.states))

    # ------------------------------------------------------------------
    def generate_reading(self, state: UnitState) -> dict[str, Any]:
        state.phase += 0.22
        profile = math.sin(state.phase / 3.0)
        load = clamp(0.48 + 0.32 * profile + float(self.rng.normal(0, 0.07)), 0.06, 1.0)

        if state.fault_remaining <= 0 and self.rng.random() < (0.006 * state.stress):
            state.active_fault = str(self.rng.choice(self.FAULT_KINDS))
            state.fault_remaining = int(self.rng.integers(7, 17))
        in_fault = state.fault_remaining > 0
        if state.fault_remaining > 0:
            state.fault_remaining -= 1
        if state.fault_remaining == 0:
            state.active_fault = None

        nominal_current = state.nominal_capacity_kwh * 1000.0 / state.nominal_voltage_v / 20.0
        charging = load < 0.38 or state.soc < 24.0
        c_rate = load * state.stress
        current = (-1.0 if charging else 1.0) * nominal_current * c_rate
        if in_fault and state.active_fault == "overcurrent":
            current *= 2.6

        resistance = 1.0 + max(0.0, 100.0 - state.soh) / 58.0
        heat_target = (
            state.ambient
            + 6.6 * (abs(current) / nominal_current) ** 2 * resistance
            + max(0.0, 82.0 - state.soh) * 0.075
            + (13.5 if in_fault and state.active_fault == "overheating" else 0.0)
        )
        state.temperature += 0.16 * (heat_target - state.temperature) + float(self.rng.normal(0, 0.32))
        state.temperature = clamp(state.temperature, 12.0, 68.0)

        ocv = state.nominal_voltage_v * (0.925 + 0.105 * state.soc / 100.0)
        voltage = ocv - 0.85 * resistance * (current / nominal_current) + float(self.rng.normal(0, 0.13))
        if in_fault and state.active_fault == "overvoltage":
            voltage += state.nominal_voltage_v * 0.085
        if in_fault and state.active_fault == "undervoltage":
            voltage -= state.nominal_voltage_v * 0.10

        state.soc = clamp(state.soc + (-1 if charging else 1) * c_rate * 0.42, 6.0, 99.5)
        state.hours += 0.5
        state.cycles += int(abs(current) / max(nominal_current, 1.0) * 0.08)
        degradation = 0.0012 + max(0.0, state.temperature - 30.0) * 0.0006 + (0.06 if in_fault and state.active_fault == "overheating" else 0.0)
        state.soh = clamp(state.soh - degradation, 35.0, 100.0)

        temperature = round(state.temperature, 2)
        if in_fault and state.active_fault == "sensor_drift":
            temperature = round(temperature + float(self.rng.uniform(6.0, 9.0)), 2)

        capacity = state.nominal_capacity_kwh * state.soh / 100.0
        return {
            "reading_id": f"RDG-{state.battery_id}-{int(time.time() * 1000)}-{self.sequences.get(state.battery_id, 0)}",
            "battery_id": state.battery_id,
            "timestamp": utc_now(),
            "temperature": temperature,
            "voltage": round(voltage, 2),
            "current": round(current, 2),
            "soc": round(state.soc, 2),
            "soh": round(state.soh, 2),
            "charging_cycles": state.cycles,
            "operating_hours": round(state.hours, 1),
            "capacity_kwh": round(capacity, 2),
            "nominal_capacity_kwh": state.nominal_capacity_kwh,
            "nominal_voltage_v": state.nominal_voltage_v,
            "power_kw": round(abs(voltage * current) / 1000.0, 3),
            "energy_kwh": round(capacity * state.soc / 100.0, 2),
            "simulated_fault": state.active_fault if in_fault else None,
            "source": "iot-simulator",
        }

    # ------------------------------------------------------------------
    def process_reading(self, reading: dict[str, Any]) -> dict[str, Any] | None:
        validation = sensor_validation(reading)
        if not validation["valid"]:
            logger.warning("Rejected invalid sensor frame: %s", validation["errors"])
            return None

        state = self.states[reading["battery_id"]]
        history = list(state.history)

        from app.ml.inference import prediction_service

        prediction = prediction_service.predict(reading, history)
        prediction_record = {
            "prediction_id": f"PRD-{reading['reading_id']}",
            "battery_id": reading["battery_id"],
            "timestamp": reading["timestamp"],
            "reading_id": reading["reading_id"],
            "features": {
                "temperature": reading["temperature"],
                "voltage": reading["voltage"],
                "current": reading["current"],
                "state_of_charge": reading["soc"],
                "charging_cycles": reading["charging_cycles"],
                "operating_hours": reading["operating_hours"],
                "historical_soh": reading["soh"],
            },
            **prediction,
        }
        faults = detect_faults(reading, history, prediction)

        edge_log = edge_processor.process(reading, history)
        repository.insert_one("sensor_readings", {**reading, "edge_processed": True,
                                                   "anomaly_detected": edge_log["anomaly"]})
        repository.insert_one("predictions", prediction_record)
        for fault in faults:
            repository.insert_one("fault_logs", fault)

        self._update_alerts(reading, faults)
        recommendation = build_recommendation(
            {**reading, "status": prediction["condition"]}, prediction, faults
        )
        repository.insert_one("maintenance_records", recommendation)

        status = prediction["condition"]
        repository.update_one(
            "battery_units",
            {"battery_id": reading["battery_id"]},
            {"$set": {
                "temperature": reading["temperature"],
                "voltage": reading["voltage"],
                "current": reading["current"],
                "soc": reading["soc"],
                "soh": reading["soh"],
                "capacity_kwh": reading["capacity_kwh"],
                "energy_stored_kwh": reading["energy_kwh"],
                "charging_cycles": reading["charging_cycles"],
                "operating_hours": reading["operating_hours"],
                "status": status,
                "predicted_rul_days": prediction["rul_days"],
                "maintenance_status": "overdue" if status == "critical" else (
                    "scheduled" if status == "warning" else "ok"
                ),
                "last_update": reading["timestamp"],
            }},
        )

        state.history.append({
            "temperature": reading["temperature"],
            "voltage": reading["voltage"],
            "current": reading["current"],
            "soc": reading["soc"],
            "soh": reading["soh"],
        })
        self._trim_history(reading["battery_id"])

        return {
            "type": "sensor_update",
            "timestamp": reading["timestamp"],
            "reading": reading,
            "prediction": {key: prediction[key] for key in (
                "predicted_soh", "rul_days", "risk_category", "maintenance_priority",
                "degradation_level", "failure_probability"
            )},
            "faults": faults,
            "edge": {
                "anomaly": edge_log["anomaly"],
                "cloud_sync": edge_log["cloud_sync"],
                "latency_ms": edge_log["processing_latency_ms"],
                "local_condition": edge_log["local_condition"],
            },
        }

    def _trim_history(self, battery_id: str) -> None:
        sequence = self.sequences.get(battery_id, 0) + 1
        self.sequences[battery_id] = sequence
        if sequence % 25 == 0:
            maximum = settings.max_readings_per_battery
            total = repository.count_documents("sensor_readings", {"battery_id": battery_id})
            if total > maximum:
                cutoff = repository.find(
                    "sensor_readings", {"battery_id": battery_id},
                    sort={"timestamp": 1}, limit=total - maximum,
                )
                if cutoff:
                    repository.delete_many("sensor_readings", {
                        "battery_id": battery_id,
                        "timestamp": {"$lte": cutoff[-1]["timestamp"]},
                    })

    def _update_alerts(self, reading: dict[str, Any], faults: list[dict[str, Any]]) -> None:
        battery_id = reading["battery_id"]
        active_categories = {fault["category"] for fault in faults}
        now = time.time()

        for fault in faults:
            key = f"{battery_id}:{fault['category']}"
            if now - self._alert_cooldown.get(key, 0.0) < 150.0:
                continue
            self._alert_cooldown[key] = now
            values = ", ".join(f"{name}={value}" for name, value in fault["sensor_values"].items())
            repository.insert_one("alerts", {
                "alert_id": f"ALT-{battery_id}-{fault['category']}-{int(now * 1000)}",
                "battery_id": battery_id,
                "category": fault["severity"],
                "severity": fault["severity"],
                "title": fault["category"].replace("_", " ").title(),
                "message": f"{fault['possible_cause']} Values: {values}.",
                "created_at": utc_now(),
                "resolved": False,
                "resolved_at": None,
                "source": fault["source"],
                "recommended_action": fault["recommended_action"],
            })

        for alert in repository.find("alerts", {"battery_id": battery_id, "resolved": False}):
            category = alert["title"].lower().replace(" ", "_")
            if category in active_categories:
                state = self.states[battery_id]
                state.fault_absence[category] = 0
                continue
            state = self.states[battery_id]
            absence = state.fault_absence.get(category, 0) + 1
            state.fault_absence[category] = absence
            if absence >= 4:
                repository.update_one("alerts", {"alert_id": alert["alert_id"]}, {"$set": {
                    "resolved": True, "resolved_at": utc_now()
                }})

    # ------------------------------------------------------------------
    async def tick(self) -> None:
        if not self.states:
            self.initialize()
        frames: list[dict[str, Any]] = []
        for battery_id, state in list(self.states.items()):
            reading = self.generate_reading(state)
            frame = await asyncio.to_thread(self.process_reading, reading)
            if frame:
                frames.append(frame)
        if not frames:
            return
        await manager.broadcast("sensors", {
            "type": "sensor_batch",
            "count": len(frames),
            "frames": frames,
            "timestamp": utc_now(),
        })
        await manager.broadcast("monitoring", {
            "type": "monitoring_update",
            "units": len(frames),
            "alerts_active": repository.count_documents("alerts", {"resolved": False}),
            "timestamp": utc_now(),
        })
        alert_frames = []
        for frame in frames:
            for fault in frame["faults"]:
                alert_frames.append({"type": "alert", "fault": fault, "timestamp": frame["timestamp"]})
        if alert_frames:
            await manager.broadcast("alerts", {
                "type": "alert_batch", "alerts": alert_frames, "timestamp": utc_now()
            })
        if time.time() - self._last_websocket_summary > 60:
            repository.flush()
            self._last_websocket_summary = time.time()

    async def start(self) -> None:
        if self.running:
            return
        self.initialize()
        self.running = True
        self._task = asyncio.create_task(self._run_loop())
        logger.info("IoT simulator started (%.1fs interval)", settings.sensor_interval_seconds)

    async def stop(self) -> None:
        self.running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        repository.flush()
        logger.info("IoT simulator stopped; local snapshot flushed")

    async def _run_loop(self) -> None:
        while self.running:
            try:
                await self.tick()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # pragma: no cover - resilience guard
                logger.exception("Simulator tick failed: %s", exc)
            await asyncio.sleep(settings.sensor_interval_seconds)

    def status(self) -> dict[str, Any]:
        return {
            "running": self.running,
            "interval_seconds": settings.sensor_interval_seconds,
            "units": len(self.states),
            "readings_generated": sum(self.sequences.values()),
            "websocket_clients": manager.connection_count(),
            "last_update": repository.find("sensor_readings", sort={"timestamp": -1}, limit=1)[0]["timestamp"]
            if repository.count_documents("sensor_readings") else None,
        }


simulator = SensorSimulator()
