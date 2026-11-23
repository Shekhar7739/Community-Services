"""Real edge-computing simulation: local filtering and lightweight inference."""
from __future__ import annotations

import logging
import threading
import time
from typing import Any

import joblib
import numpy as np
import pandas as pd

from app.config import MODEL_DIR
from app.database.repository import repository, utc_now
from app.ml.inference import (
    EDGE_FEATURE_INDEXES, FEATURES, prediction_service,
)
from app.services.fault_detection import THRESHOLDS, nominal_current

logger = logging.getLogger(__name__)


class EdgeProcessor:
    """Processes sensor frames locally, forwarding only important events."""

    DEVICE_ID = "EDGE-GW-01"
    HEARTBEAT_EVERY = 10

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._model: Any = None
        self._preprocessor: dict[str, Any] | None = None
        self._feature_names: list[str] = []
        self._labels: list[str] = ["healthy", "warning", "critical"]
        self._counters = {
            "readings_processed": 0,
            "anomalies_detected": 0,
            "readings_transmitted": 0,
            "transmissions_suppressed": 0,
            "last_latency_ms": 0.0,
            "last_sync_at": None,
            "last_processed_at": None,
        }

    def _load_model(self) -> Any:
        if self._model is not None:
            return self._model
        with self._lock:
            if self._model is None:
                try:
                    self._model = joblib.load(MODEL_DIR / "edge_model.joblib")
                    preprocessor = joblib.load(MODEL_DIR / "preprocessor.joblib")
                    self._preprocessor = preprocessor
                    self._feature_names = list(preprocessor["feature_names"])[:6]
                    self._labels = list(preprocessor["label_encoder"].classes_)
                except Exception as exc:  # pragma: no cover - artifact guard
                    logger.warning("Edge model unavailable: %s", exc)
                return self._model

    def _vector(self, reading: dict[str, Any], history: list[dict[str, Any]] | None = None) -> np.ndarray:
        """Apply the same preprocessing used during edge-model training."""
        row = prediction_service.build_feature_row(reading, history or [])
        if not self._preprocessor:
            return np.array([[row[name] for name in FEATURES]], dtype=float)[:, EDGE_FEATURE_INDEXES]

        # The shared scaler was fitted on all 21 inference features, while the
        # compact edge tree consumes only a five-feature subset.
        frame = pd.DataFrame([[row[name] for name in FEATURES]], columns=FEATURES)
        imputed = self._preprocessor["imputer"].transform(frame)
        transformed = self._preprocessor["scaler"].transform(imputed)
        return transformed[:, EDGE_FEATURE_INDEXES]

    def process(self, reading: dict[str, Any], history: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """Run local validation, threshold checks and inference on one frame."""
        started = time.perf_counter()
        temperature = float(reading.get("temperature") or 0.0)
        voltage = float(reading.get("voltage") or 0.0)
        current = float(reading.get("current") or 0.0)
        nominal_v = float(reading.get("nominal_voltage_v") or 51.2)
        nominal_a = nominal_current(reading)

        threshold_violations: list[str] = []
        if temperature >= THRESHOLDS.temperature_warning_c:
            threshold_violations.append("high_temperature")
        if voltage >= nominal_v * THRESHOLDS.voltage_high_warning_ratio:
            threshold_violations.append("overvoltage")
        if voltage <= nominal_v * THRESHOLDS.voltage_low_warning_ratio:
            threshold_violations.append("undervoltage")
        if abs(current) >= nominal_a * THRESHOLDS.current_warning_c_rate:
            threshold_violations.append("overcurrent")

        model = self._load_model()
        local_condition = "unknown"
        if model is not None:
            index = int(model.predict(self._vector(reading, history))[0])
            local_condition = str(self._labels[index]) if index < len(self._labels) else "unknown"

        anomaly = bool(threshold_violations) or local_condition in ("warning", "critical")
        with self._lock:
            self._counters["readings_processed"] += 1
            count = self._counters["readings_processed"]
            if anomaly:
                self._counters["anomalies_detected"] += 1
            heartbeat = count % self.HEARTBEAT_EVERY == 0
            transmit = anomaly or heartbeat
            if transmit:
                self._counters["readings_transmitted"] += 1
                self._counters["last_sync_at"] = utc_now()
            else:
                self._counters["transmissions_suppressed"] += 1
            latency_ms = round((time.perf_counter() - started) * 1000.0, 4)
            self._counters["last_latency_ms"] = latency_ms
            self._counters["last_processed_at"] = utc_now()

            log = {
                "log_id": f"EDGE-{int(time.time() * 1000)}-{count}",
                "device_id": self.DEVICE_ID,
                "battery_id": reading.get("battery_id"),
                "timestamp": utc_now(),
                "temperature_c": round(temperature, 2),
                "anomaly": anomaly,
                "local_condition": local_condition,
                "threshold_violations": threshold_violations,
                "model_used": model is not None,
                "processing_latency_ms": latency_ms,
                "cloud_sync": transmit,
                "reason": "anomaly" if anomaly else ("heartbeat" if heartbeat else "local-only"),
            }
            repository.insert_one("edge_device_logs", log)
            return log

    def status(self) -> dict[str, Any]:
        with self._lock:
            counters = dict(self._counters)
        processed = max(counters["readings_processed"], 1)
        suppression_rate = counters["transmissions_suppressed"] / processed
        recent_logs = repository.find("edge_device_logs", sort={"timestamp": -1}, limit=12)
        return {
            "device_id": self.DEVICE_ID,
            "online": True,
            "processing_status": "active" if self._counters["readings_processed"] else "idle",
            "firmware": "gridguard-edge-sim-1.0",
            "model_loaded": self._load_model() is not None,
            **counters,
            "transmission_reduction_pct": round(suppression_rate * 100.0, 2),
            "average_latency_ms": round(
                sum(float(log.get("processing_latency_ms") or 0) for log in recent_logs) / len(recent_logs), 4
            ) if recent_logs else 0.0,
            "cloud_sync_status": "connected" if counters["last_sync_at"] else "awaiting first sync",
            "recent_logs": recent_logs,
            "explanation": (
                "Edge processing validates and classifies each frame on the gateway. Only anomalies "
                "and periodic heartbeats are sent to the cloud, reducing bandwidth and latency."
            ),
        }


edge_processor = EdgeProcessor()
