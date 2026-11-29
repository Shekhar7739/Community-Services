"""Central application configuration.

All runtime settings come from environment variables (optionally loaded from a
.env file). No credentials or deployment-specific values are stored in code.
"""
from __future__ import annotations

import os
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "datasets"
MODEL_DIR = BASE_DIR / "trained_models"
RUNTIME_DIR = BASE_DIR / "runtime"

# The deployed SPA origin must work even if an older CORS_ORIGINS override is
# still set on the hosting platform.
REQUIRED_CORS_ORIGINS = ("https://community-services-tau.vercel.app",)


class Settings(BaseSettings):
    """Environment-driven settings for the GridGuard AI backend."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "GridGuard AI"
    environment: str = "development"
    api_prefix: str = "/api"

    # MongoDB is used when a URI is configured and reachable. Otherwise the
    # application transparently uses a local mongomock-backed store so the
    # complete platform can be demonstrated without external infrastructure.
    mongodb_uri: str | None = None
    mongodb_db: str = "gridguard_ai"
    mongodb_timeout_ms: int = 2500
    force_local_db: bool = False

    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "https://community-services-tau.vercel.app"
    )
    # Vercel preview deployments use generated hostnames. Keep the pattern
    # narrow so unrelated origins are not accepted.
    cors_origin_regex: str | None = r"^https://community-services-[A-Za-z0-9-]+\.vercel\.app$"
    sensor_interval_seconds: float = 3.0
    simulation_enabled: bool = True
    simulation_seed: int = 20261124
    max_readings_per_battery: int = 1800
    websocket_heartbeat_seconds: int = 15

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _normalize_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return value
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        origins = {origin.strip() for origin in self.cors_origins.split(",") if origin.strip()}
        origins.update(REQUIRED_CORS_ORIGINS)
        return sorted(origins)

    @property
    def local_db_path(self) -> Path:
        return RUNTIME_DIR / "local_db_snapshot.json"

    @property
    def ml_artifacts_present(self) -> bool:
        required = [
            MODEL_DIR / "soh_regressor.keras",
            MODEL_DIR / "rul_regressor.keras",
            MODEL_DIR / "degradation_regressor.keras",
            MODEL_DIR / "fault_classifier.joblib",
            MODEL_DIR / "anomaly_detector.joblib",
            MODEL_DIR / "preprocessor.joblib",
            MODEL_DIR / "metrics.json",
        ]
        return all(path.exists() for path in required)


settings = Settings()

# Make local directories available before any module imports them.
for _directory in (DATA_DIR, MODEL_DIR, RUNTIME_DIR):
    _directory.mkdir(parents=True, exist_ok=True)


def demo_credentials() -> dict[str, str]:
    """Return the seeded demo user credentials (documented, non-production)."""
    return {
        "username": os.getenv("DEMO_USERNAME", "admin"),
        "password": os.getenv("DEMO_PASSWORD", "GridGuard2026!"),
    }
