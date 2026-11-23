"""Health and system information endpoints."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter

from app.api.deps import ok
from app.config import settings
from app.database.repository import repository
from app.iot.simulator import simulator
from app.ml.inference import prediction_service
from app.websocket.manager import manager

router = APIRouter(tags=["system"])


@router.get("/health")
def health() -> dict[str, Any]:
    return ok({
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": repository.stats(),
        "ml_ready": prediction_service.ready,
        "simulator": simulator.status(),
        "websocket_clients": manager.connection_count(),
    })


@router.get("/config")
def public_config() -> dict[str, Any]:
    """Only non-sensitive, frontend-safe configuration."""
    return ok({
        "app_name": settings.app_name,
        "environment": settings.environment,
        "sensor_interval_seconds": settings.sensor_interval_seconds,
        "simulation_enabled": settings.simulation_enabled,
        "ml_ready": prediction_service.ready,
    })
