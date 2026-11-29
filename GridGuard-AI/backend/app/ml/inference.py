"""Load trained artifacts and produce predictions for live sensor readings."""
from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from app.config import MODEL_DIR

logger = logging.getLogger(__name__)

FEATURES = [
    "temperature", "voltage", "current", "state_of_charge",
    "charging_cycles", "operating_hours",
    "temperature_lag1", "temperature_lag3", "temperature_lag6",
    "voltage_lag1", "voltage_lag3", "voltage_lag6",
    "current_lag1", "current_lag3", "current_lag6",
    "state_of_charge_lag1", "state_of_charge_lag3", "state_of_charge_lag6",
    "state_of_health_lag1", "state_of_health_lag3", "state_of_health_lag6",
]

# Compact feature set for the edge gateway. Including a current-health proxy is
# essential: electrical readings alone cannot reliably separate healthy units
# from degraded ones. The lag1 column falls back to the live SOH reading.
EDGE_FEATURES = [
    "temperature", "voltage", "current", "state_of_charge", "state_of_health_lag1",
]
EDGE_FEATURE_INDEXES = [FEATURES.index(name) for name in EDGE_FEATURES]

LAGS = (1, 3, 6)
LAGGED_SENSORS = ("temperature", "voltage", "current", "state_of_charge", "state_of_health")


class PredictionService:
    """Thread-safe singleton inference service."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._artifacts: dict[str, Any] | None = None
        self._load_error: str | None = None

    def _load(self) -> dict[str, Any] | None:
        if self._artifacts is not None:
            return self._artifacts
        with self._lock:
            if self._artifacts is not None:
                return self._artifacts
            try:
                preprocessor = joblib.load(MODEL_DIR / "preprocessor.joblib")
                artifacts: dict[str, Any] = {
                    "preprocessor": preprocessor,
                    "classifier": joblib.load(MODEL_DIR / "fault_classifier.joblib"),
                    "anomaly": joblib.load(MODEL_DIR / "anomaly_detector.joblib"),
                    # The sklearn fallback bundle is large; load it only when a
                    # Keras model is unavailable. This keeps peak memory lower
                    # on small Render instances.
                    "fallbacks": None,
                    "keras": {},
                }
                metrics_path = MODEL_DIR / "metrics.json"
                artifacts["metrics"] = (
                    json.loads(metrics_path.read_text(encoding="utf-8"))
                    if metrics_path.exists() else {}
                )
                try:
                    from tensorflow import keras

                    for name in ("soh", "rul", "degradation"):
                        artifact_path = MODEL_DIR / f"{name}_regressor.keras"
                        if artifact_path.exists():
                            artifacts["keras"][name] = keras.models.load_model(artifact_path, compile=False)
                except Exception as exc:  # pragma: no cover - optional dependency
                    logger.warning("TensorFlow models unavailable at inference: %s", exc)

                self._artifacts = artifacts
                return artifacts
            except Exception as exc:
                self._load_error = f"{type(exc).__name__}: {exc}"
                logger.error("Could not load ML artifacts: %s", self._load_error)
                return None

    @property
    def ready(self) -> bool:
        return self._load() is not None

    @property
    def load_error(self) -> str | None:
        return self._load_error

    def _fallback_regressors(self) -> dict[str, Any] | None:
        """Load the large sklearn regressor bundle only when it is needed."""
        artifacts = self._load()
        if artifacts is None:
            return None
        with self._lock:
            if artifacts["fallbacks"] is None:
                try:
                    artifacts["fallbacks"] = joblib.load(MODEL_DIR / "fallback_regressors.joblib")
                except Exception as exc:
                    logger.error("Could not load fallback regressors: %s", exc)
                    return None
            return artifacts["fallbacks"]

    def metrics(self) -> dict[str, Any]:
        artifacts = self._load()
        if not artifacts:
            return {
                "available": False,
                "error": self._load_error or "Models are not trained yet",
                "disclaimer": "Demonstration results on synthetic data; not validated industrial performance.",
            }
        result = dict(artifacts["metrics"])
        result["available"] = True
        result["loaded_models"] = {
            "keras": sorted(artifacts["keras"].keys()),
            "sklearn": ["fault_classifier", "anomaly_detector"]
            + (["fallback_regressors"] if artifacts["fallbacks"] else []),
        }
        return result

    # ------------------------------------------------------------------
    def build_feature_row(self, reading: dict[str, Any], history: list[dict[str, Any]]) -> dict[str, float]:
        """Assemble one temporal-window feature row with safe lag fallback."""
        history = history[-6:]
        def lag_of(column: str, lag: int) -> float:
            if len(history) >= lag:
                value = history[-lag].get(column)
            else:
                value = None
            if value is None or (isinstance(value, float) and np.isnan(value)):
                value = reading.get(column, reading.get("state_of_health" if column == "state_of_health" else 0.0))
            return float(value or 0.0)

        row: dict[str, float] = {
            "temperature": float(reading.get("temperature") or 25.0),
            "voltage": float(reading.get("voltage") or 0.0),
            "current": float(reading.get("current") or 0.0),
            "state_of_charge": float(reading.get("soc", reading.get("state_of_charge", 50.0)) or 50.0),
            "charging_cycles": float(reading.get("charging_cycles") or reading.get("cycles") or 0),
            "operating_hours": float(reading.get("operating_hours") or 0),
        }
        for column in LAGGED_SENSORS:
            source = "soc" if column == "state_of_charge" else column
            if column == "state_of_health":
                source = "soh"
            for lag in LAGS:
                row[f"{column}_lag{lag}"] = lag_of(source, lag)
        return {name: row.get(name, 0.0) for name in FEATURES}

    def predict(self, reading: dict[str, Any], history: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        artifacts = self._load()
        if not artifacts:
            return self._heuristic_prediction(reading)

        preprocessor = artifacts["preprocessor"]
        row = self.build_feature_row(reading, history or [])
        values = pd.DataFrame([[row[name] for name in FEATURES]], columns=FEATURES)
        transformed = preprocessor["scaler"].transform(
            preprocessor["imputer"].transform(values)
        )

        estimates: dict[str, float] = {}
        sources: list[str] = []
        transformed_targets = preprocessor.get("target_transforms", {})
        target_scalers = preprocessor.get("target_scalers", {})
        fallbacks: dict[str, Any] | None = None
        for name in ("soh", "rul", "degradation"):
            scaled: float | None = None
            model = artifacts["keras"].get(name)
            if model is not None:
                try:
                    scaled = float(np.asarray(model.predict(transformed, verbose=0)).ravel()[0])
                    sources.append("Keras")
                except Exception as exc:
                    logger.warning("Keras %s inference failed; trying sklearn fallback: %s", name, exc)
            if scaled is None:
                if fallbacks is None:
                    fallbacks = self._fallback_regressors()
                fallback_model = (fallbacks or {}).get(name)
                if fallback_model is None:
                    logger.error("No usable regressor for %s; using heuristic fallback", name)
                    return self._heuristic_prediction(reading)
                scaled = float(fallback_model.predict(transformed)[0])
                sources.append("sklearn")
            stats = target_scalers.get(name)
            value = scaled * stats["std"] + stats["mean"] if stats else scaled
            estimates[name] = float(np.expm1(value)) if name in transformed_targets else value

        classifier = artifacts["classifier"]
        try:
            class_index = int(classifier.predict(transformed)[0])
            labels = list(preprocessor["label_encoder"].classes_)
            condition = str(labels[class_index]) if class_index < len(labels) else "healthy"
            probabilities = classifier.predict_proba(transformed)[0]
            class_probability = float(probabilities[class_index])
            anomaly_score = float(artifacts["anomaly"].decision_function(transformed)[0])
        except Exception as exc:
            logger.error("Classifier/anomaly inference failed; using heuristic fallback: %s", exc)
            return self._heuristic_prediction(reading)

        # Physical safety overrides: model output never masks a hard threshold breach.
        temperature = row["temperature"]
        voltage = row["voltage"]
        nominal = float(reading.get("nominal_voltage_v") or 51.2)
        soh_estimate = float(np.clip(estimates["soh"], 20.0, 100.0))
        hard_critical = (
            temperature >= 45.0
            or soh_estimate <= 60.0
            or voltage >= nominal * 1.10
            or voltage <= nominal * 0.87
        )
        if hard_critical:
            condition = "critical"

        priority = {
            "healthy": "Low",
            "warning": "High",
            "critical": "Immediate",
        }.get(condition, "Low")

        return {
            "degradation_level": round(float(abs(estimates["degradation"]) * 100.0), 4),
            "predicted_soh": round(soh_estimate, 2),
            "rul_days": int(max(0.0, float(estimates["rul"]))),
            "risk_category": condition.capitalize(),
            "condition": condition,
            "failure_probability": round(class_probability, 4),
            "anomaly_score": round(anomaly_score, 4),
            "maintenance_priority": priority,
            "model_source": "TensorFlow/Keras + scikit-learn" if "Keras" in sources else "scikit-learn",
            "model_version": artifacts["metrics"].get("model_version", "unversioned"),
            "physical_override_applied": hard_critical,
        }

    @staticmethod
    def _heuristic_prediction(reading: dict[str, Any]) -> dict[str, Any]:
        """Clearly labelled fallback used only before models are trained."""
        temperature = float(reading.get("temperature") or 25.0)
        soh = float(reading.get("soh") or 85.0)
        cycles = float(reading.get("charging_cycles") or reading.get("cycles") or 0)
        condition = "critical" if temperature > 45 or soh < 65 else ("warning" if temperature > 37 or soh < 78 else "healthy")
        return {
            "degradation_level": round(max(0.01, (100.0 - soh) / max(cycles, 1) * 10), 4),
            "predicted_soh": round(soh, 2),
            "rul_days": max(0, int((soh - 70) * 80)),
            "risk_category": condition.capitalize(),
            "condition": condition,
            "failure_probability": 0.5,
            "anomaly_score": 0.0,
            "maintenance_priority": {"healthy": "Low", "warning": "High", "critical": "Immediate"}[condition],
            "model_source": "untrained heuristic (train_model.py required)",
            "model_version": "none",
            "physical_override_applied": False,
        }


prediction_service = PredictionService()
