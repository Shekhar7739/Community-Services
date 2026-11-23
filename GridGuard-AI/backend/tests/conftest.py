"""Pytest fixtures: isolated in-memory database and API client."""
from __future__ import annotations

import os

os.environ.setdefault("FORCE_LOCAL_DB", "true")
os.environ.setdefault("SIMULATION_ENABLED", "false")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

import mongomock  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database.repository import repository  # noqa: E402
from app.main import app  # noqa: E402
from app.models.fleet import seed_database  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_database():
    """Fresh in-memory database per test, with no disk snapshot writes."""
    repository._client = mongomock.MongoClient()
    repository._database = repository._client["gridguard_test"]
    repository.backend = "test"
    repository._create_indexes()
    seed_database(force=True)
    yield


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def sample_reading() -> dict:
    return {
        "reading_id": "RDG-TEST-001",
        "battery_id": "ESS-001",
        "timestamp": "2026-01-01T00:00:00+00:00",
        "temperature": 31.5,
        "voltage": 51.2,
        "current": 12.0,
        "soc": 70.0,
        "soh": 92.0,
        "charging_cycles": 400,
        "operating_hours": 12000,
        "capacity_kwh": 200.0,
        "nominal_capacity_kwh": 220.0,
        "nominal_voltage_v": 51.2,
        "power_kw": 0.6,
        "energy_kwh": 140.0,
    }
