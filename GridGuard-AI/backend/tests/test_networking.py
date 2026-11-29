"""Networking regression tests for the deployed SPA/backend integration."""
from __future__ import annotations

from app.config import REQUIRED_CORS_ORIGINS, Settings
from app.main import app

PRODUCTION_ORIGIN = REQUIRED_CORS_ORIGINS[0]

# Mirrors the paths built by frontend/src/services/api.js. Keeping this list
# explicit prevents a frontend call from silently pointing at a missing route.
FRONTEND_ENDPOINTS = {
    ("GET", "/health"),
    ("GET", "/config"),
    ("GET", "/dashboard/overview"),
    ("GET", "/batteries"),
    ("GET", "/batteries/{battery_id}"),
    ("GET", "/batteries/{battery_id}/history"),
    ("GET", "/sensors/latest"),
    ("GET", "/sensors/history/{battery_id}"),
    ("GET", "/sensors/status"),
    ("GET", "/predictions"),
    ("GET", "/predictions/{battery_id}"),
    ("POST", "/predictions/analyze"),
    ("GET", "/faults"),
    ("GET", "/faults/stats"),
    ("GET", "/alerts"),
    ("GET", "/alerts/stats"),
    ("PATCH", "/alerts/{alert_id}/resolve"),
    ("GET", "/maintenance"),
    ("GET", "/maintenance/summary"),
    ("GET", "/analytics"),
    ("GET", "/analytics/export"),
    ("GET", "/edge/status"),
    ("GET", "/edge/logs"),
    ("GET", "/model/metrics"),
    ("GET", "/model/info"),
    ("GET", "/impact"),
}


def test_production_origin_is_always_allowed_even_when_overridden():
    configured = Settings(cors_origins="https://example.com")
    assert PRODUCTION_ORIGIN in configured.cors_origin_list
    assert "https://example.com" in configured.cors_origin_list


def test_preflight_allows_production_origin(client):
    response = client.options(
        "/api/health",
        headers={
            "Origin": PRODUCTION_ORIGIN,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == PRODUCTION_ORIGIN
    allowed_methods = response.headers["access-control-allow-methods"].upper()
    for method in ("GET", "POST", "PATCH", "OPTIONS"):
        assert method in allowed_methods
    assert "content-type" in response.headers["access-control-allow-headers"].lower()


def test_simple_get_includes_cors_header(client):
    response = client.get("/api/health", headers={"Origin": PRODUCTION_ORIGIN})
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == PRODUCTION_ORIGIN
    assert response.json()["status"] == "success"


def test_preflight_rejects_unrelated_origin(client):
    response = client.options(
        "/api/health",
        headers={
            "Origin": "https://unrelated.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_all_frontend_endpoint_paths_are_registered():
    # Use the OpenAPI schema so included routers are flattened regardless of
    # the FastAPI version's internal route representation.
    registered = {
        (method.upper(), path)
        for path, operations in app.openapi()["paths"].items()
        for method in operations
    }
    missing = sorted(
        (method, f"/api{path}")
        for method, path in FRONTEND_ENDPOINTS
        if (method, f"/api{path}") not in registered
    )
    assert missing == []


def test_all_websocket_channels_are_registered(client):
    for channel in ("sensors", "alerts", "monitoring"):
        with client.websocket_connect(f"/ws/{channel}") as websocket:
            websocket.send_text("networking-test")
            assert websocket.receive_json()["type"] == "ack"
