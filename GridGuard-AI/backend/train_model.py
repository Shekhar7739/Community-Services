#!/usr/bin/env python3
"""Train and persist all GridGuard AI models.

Run from the backend directory:

    python train_model.py

Artifacts written to ``trained_models/``:
  soh_regressor.keras, rul_regressor.keras, degradation_regressor.keras
  fault_classifier.joblib, anomaly_detector.joblib, preprocessor.joblib
  fallback_regressors.joblib, metrics.json

The demonstration disclaimer is written into metrics.json and must be shown
wherever metrics are displayed in the UI.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import (
    IsolationForest,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.tree import DecisionTreeClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.preprocessing import LabelEncoder, StandardScaler

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from app.config import MODEL_DIR, settings  # noqa: E402
from app.ml.inference import EDGE_FEATURES, EDGE_FEATURE_INDEXES  # noqa: E402
from app.ml.dataset import (  # noqa: E402
    DATASET_PATH,
    SAMPLE_PATH,
    add_lag_features,
    generate_and_save,
    save_dataset,
)

FEATURES = [
    "temperature",
    "voltage",
    "current",
    "state_of_charge",
    "charging_cycles",
    "operating_hours",
    "temperature_lag1",
    "temperature_lag3",
    "temperature_lag6",
    "voltage_lag1",
    "voltage_lag3",
    "voltage_lag6",
    "current_lag1",
    "current_lag3",
    "current_lag6",
    "state_of_charge_lag1",
    "state_of_charge_lag3",
    "state_of_charge_lag6",
    "state_of_health_lag1",
    "state_of_health_lag3",
    "state_of_health_lag6",
]

REGRESSION_TARGETS = {
    "soh": "state_of_health",
    "rul": "remaining_useful_life",
    "degradation": "degradation_rate",
}

# Optional log-space training for heavy-tailed targets. The generated dataset
# keeps degradation and RUL in a bounded physical range, so raw space performs best.
TARGET_TRANSFORMS: dict[str, str] = {}


def transform_target(name: str, values: Any) -> Any:
    return np.log1p(np.asarray(values, dtype=float)) if name in TARGET_TRANSFORMS else np.asarray(values, dtype=float)


def inverse_target(name: str, values: Any) -> Any:
    return np.expm1(np.asarray(values, dtype=float)) if name in TARGET_TRANSFORMS else np.asarray(values, dtype=float)


def build_keras_model(input_dim: int) -> object:
    import tensorflow as tf
    from tensorflow import keras

    model = keras.Sequential([
        keras.layers.Input(shape=(input_dim,)),
        keras.layers.Dense(96, activation="relu", kernel_regularizer=keras.regularizers.l2(1e-4)),
        keras.layers.BatchNormalization(),
        keras.layers.Dropout(0.12),
        keras.layers.Dense(48, activation="relu"),
        keras.layers.Dropout(0.08),
        keras.layers.Dense(1, activation="linear"),
    ])
    model.compile(optimizer=keras.optimizers.Adam(learning_rate=0.0015),
                  loss="mse", metrics=["mae"])
    return model


def _regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    return {
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 5),
        "rmse": round(float(np.sqrt(mean_squared_error(y_true, y_pred))), 5),
        "r2": round(float(r2_score(y_true, y_pred)), 5),
    }


def main(force_dataset: bool = False) -> dict[str, object]:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    path = generate_and_save(force=force_dataset)
    raw = pd.read_csv(path)
    framed = add_lag_features(raw)
    sample_frame = framed.copy().groupby("battery_id", group_keys=False).head(10)
    save_dataset(sample_frame.drop(columns=[c for c in sample_frame.columns if c.startswith("_")]), SAMPLE_PATH)

    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=settings.simulation_seed)
    train_idx, test_idx = next(splitter.split(framed, groups=framed["battery_id"]))

    train_df = framed.iloc[train_idx].copy()
    test_df = framed.iloc[test_idx].copy()

    imputer = SimpleImputer(strategy="median")
    scaler = StandardScaler()
    x_train = scaler.fit_transform(imputer.fit_transform(train_df[FEATURES]))
    x_test = scaler.transform(imputer.transform(test_df[FEATURES]))

    label_encoder = LabelEncoder()
    y_class_train = label_encoder.fit_transform(train_df["condition"])
    y_class_test = label_encoder.transform(test_df["condition"])

    classifier = RandomForestClassifier(
        n_estimators=260,
        max_depth=16,
        min_samples_leaf=2,
        class_weight="balanced_subsample",
        random_state=settings.simulation_seed,
        n_jobs=-1,
    )
    target_scalers: dict[str, dict[str, float]] = {}
    for name, target_column in REGRESSION_TARGETS.items():
        values = transform_target(name, train_df[target_column])
        target_scalers[name] = {
            "mean": float(np.mean(values)),
            "std": float(max(np.std(values), 1e-8)),
        }

    def scale_target(name: str, values: Any) -> Any:
        stats = target_scalers[name]
        return (transform_target(name, values) - stats["mean"]) / stats["std"]

    def unscale_target(name: str, values: Any) -> Any:
        stats = target_scalers[name]
        return inverse_target(name, np.asarray(values, dtype=float) * stats["std"] + stats["mean"])

    classifier.fit(x_train, y_class_train)
    y_class_pred = classifier.predict(x_test)

    healthy_train = x_train[y_class_train == label_encoder.transform(["healthy"])[0]]
    anomaly_detector = IsolationForest(
        n_estimators=180,
        contamination=0.05,
        random_state=settings.simulation_seed,
        n_jobs=-1,
    )
    anomaly_detector.fit(healthy_train if len(healthy_train) > 30 else x_train)

    metrics: dict[str, object] = {
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "model_version": "gridguard-ml-v1.0",
        "dataset": {
            "path": str(path.relative_to(ROOT)),
            "records_total": int(len(raw)),
            "records_after_windowing": int(len(framed)),
            "battery_units": int(framed["battery_id"].nunique()),
            "train_records": int(len(train_df)),
            "test_records": int(len(test_df)),
            "split": "GroupShuffleSplit by battery_id (80/20) - no unit appears in both sets",
            "missing_values_imputed": int(raw[["temperature", "voltage", "current"]].isna().sum().sum()),
            "synthetic": True,
        },
        "features": FEATURES,
        "classification": {
            "model": "RandomForestClassifier",
            "labels": list(label_encoder.classes_),
            "accuracy": round(float(accuracy_score(y_class_test, y_class_pred)), 5),
            "precision": round(float(precision_score(y_class_test, y_class_pred, average="weighted", zero_division=0)), 5),
            "recall": round(float(recall_score(y_class_test, y_class_pred, average="weighted", zero_division=0)), 5),
            "f1": round(float(f1_score(y_class_test, y_class_pred, average="weighted", zero_division=0)), 5),
            "confusion_matrix": confusion_matrix(y_class_test, y_class_pred).tolist(),
        },
        "regression": {},
        "anomaly_detection": {
            "model": "IsolationForest",
            "trained_on": "healthy-condition training records only",
        },
        "keras_available": False,
        "disclaimer": (
            "Demonstration results on reproducible synthetic data. These metrics are NOT "
            "validated industrial performance and must not be used for safety-critical decisions."
        ),
    }

    # A scikit-learn fallback guarantees predictions even if TensorFlow is absent.
    fallback_regressors: dict[str, RandomForestRegressor] = {}
    for name, target_column in REGRESSION_TARGETS.items():
        fallback = RandomForestRegressor(
            n_estimators=180,
            max_depth=15,
            min_samples_leaf=2,
            random_state=settings.simulation_seed,
            n_jobs=-1,
        )
        fallback.fit(x_train, scale_target(name, train_df[target_column]))
        fallback_regressors[name] = fallback
        fallback_prediction = unscale_target(name, fallback.predict(x_test))
        metrics["regression"][name] = {
            "target": target_column,
            "fallback_model": "RandomForestRegressor",
            "target_space": "log1p" if name in TARGET_TRANSFORMS else "raw",
            **_regression_metrics(test_df[target_column].to_numpy(), fallback_prediction),
        }

    joblib.dump(
        {
            "imputer": imputer,
            "scaler": scaler,
            "label_encoder": label_encoder,
            "feature_names": FEATURES,
            "keras_input_dim": len(FEATURES),
            "target_transforms": TARGET_TRANSFORMS,
            "target_scalers": target_scalers,
        },
        MODEL_DIR / "preprocessor.joblib",
    )
    joblib.dump(classifier, MODEL_DIR / "fault_classifier.joblib")
    joblib.dump(anomaly_detector, MODEL_DIR / "anomaly_detector.joblib")
    joblib.dump(fallback_regressors, MODEL_DIR / "fallback_regressors.joblib")

    # Compact model for the edge-processing simulation (5 numeric inputs).
    edge_model = DecisionTreeClassifier(
        max_depth=6, min_samples_leaf=5, random_state=settings.simulation_seed
    )
    edge_model.fit(x_train[:, EDGE_FEATURE_INDEXES], y_class_train)
    edge_predictions = edge_model.predict(x_test[:, EDGE_FEATURE_INDEXES])
    joblib.dump(edge_model, MODEL_DIR / "edge_model.joblib")
    metrics["edge_model"] = {
        "model": "DecisionTreeClassifier (max_depth=6)",
        "inputs": EDGE_FEATURES,
        "accuracy": round(float(accuracy_score(y_class_test, edge_predictions)), 5),
        "f1": round(float(f1_score(y_class_test, edge_predictions, average="weighted", zero_division=0)), 5),
    }

    try:
        import tensorflow as tf  # noqa: F401
        from tensorflow import keras

        for name, target_column in REGRESSION_TARGETS.items():
            model = build_keras_model(len(FEATURES))
            early_stop = keras.callbacks.EarlyStopping(
                monitor="val_loss", patience=6, restore_best_weights=True
            )
            model.fit(
                x_train,
                scale_target(name, train_df[target_column]),
                epochs=45,
                batch_size=256,
                validation_split=0.15,
                callbacks=[early_stop],
                verbose=0,
            )
            model.save(MODEL_DIR / f"{name}_regressor.keras")
            predictions = unscale_target(name, model.predict(x_test, verbose=0).ravel())
            metrics["regression"][name].update({
                "model": "TensorFlow/Keras MLP (temporal-window features)",
                **_regression_metrics(test_df[target_column].to_numpy(), predictions),
            })
        metrics["keras_available"] = True
        metrics["tensorflow_version"] = tf.__version__
    except Exception as exc:  # pragma: no cover - environment dependent
        metrics["keras_error"] = f"{type(exc).__name__}: {exc}"
        print(f"TensorFlow training unavailable, sklearn fallback retained: {exc}")

    (MODEL_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(f"Training complete. Artifacts in {MODEL_DIR}")
    print(f"Classification accuracy: {metrics['classification']['accuracy']:.4f}")
    for name, values in metrics["regression"].items():
        print(f"  {name}: MAE={values['mae']} RMSE={values['rmse']} R2={values['r2']}")
    return metrics


if __name__ == "__main__":
    main(force_dataset="--force-dataset" in sys.argv)
