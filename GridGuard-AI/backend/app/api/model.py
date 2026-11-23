"""Model metadata and performance metrics API."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import ok
from app.ml.inference import FEATURES, prediction_service

router = APIRouter(prefix="/model", tags=["model"])


@router.get("/metrics")
def metrics() -> dict[str, Any]:
    return ok(prediction_service.metrics())


@router.get("/info")
def info() -> dict[str, Any]:
    return ok({
        "features": FEATURES,
        "feature_count": len(FEATURES),
        "ready": prediction_service.ready,
        "load_error": prediction_service.load_error,
        "pipeline": [
            "Physics-informed synthetic telemetry generator (6,480 records)",
            "Per-unit group split: no battery appears in both train and test sets",
            "Median imputation + standardisation fitted on training data only",
            "TensorFlow/Keras MLP regressors: SOH, RUL, degradation",
            "RandomForest classifier: Healthy / Warning / Critical",
            "Isolation Forest anomaly score trained on healthy records",
            "Compact DecisionTree for edge inference",
        ],
    })
