"""Backend API endpoint tests."""
from __future__ import annotations


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["data"]["status"] == "healthy"
    assert payload["data"]["database"]["backend"] in ("local", "test")


def test_dashboard_overview(client):
    response = client.get("/api/dashboard/overview")
    assert response.status_code == 200
    kpis = response.json()["data"]["kpis"]
    assert kpis["total_units"] == 12
    assert kpis["healthy_units"] + kpis["warning_units"] + kpis["critical_units"] == 12
    assert kpis["average_health"] > 0
    assert kpis["total_energy_stored_kwh"] > 0


def test_batteries_search_sort_filter(client):
    all_units = client.get("/api/batteries").json()["data"]
    assert len(all_units) == 12
    assert [unit["battery_id"] for unit in all_units] == sorted(unit["battery_id"] for unit in all_units)

    filtered = client.get("/api/batteries", params={"status": "critical"}).json()["data"]
    assert filtered and all(unit["status"] == "critical" for unit in filtered)

    searched = client.get("/api/batteries", params={"search": "ESS-001"}).json()["data"]
    assert len(searched) == 1
    assert searched[0]["battery_id"] == "ESS-001"

    detail = client.get("/api/batteries/ESS-001")
    assert detail.status_code == 200
    assert detail.json()["data"]["battery"]["battery_id"] == "ESS-001"
    assert client.get("/api/batteries/DOES-NOT-EXIST").status_code == 404


def test_prediction_analyze(client):
    response = client.post("/api/predictions/analyze", json={
        "battery_id": "ESS-001", "temperature": 49.0
    })
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["prediction"]["model_source"] != "untrained heuristic (train_model.py required)"
    assert 0 <= data["prediction"]["predicted_soh"] <= 100
    assert data["prediction"]["rul_days"] >= 0
    assert data["prediction"]["risk_category"] in ("Healthy", "Warning", "Critical")
    assert data["maintenance"]["rul_is_approximation"] is True
    assert client.post("/api/predictions/analyze", json={"battery_id": "NOPE"}).status_code == 404


def test_alerts_resolve(client):
    from app.database.repository import repository, utc_now

    alert_id = "ALT-TEST-001"
    repository.insert_one("alerts", {
        "alert_id": alert_id, "battery_id": "ESS-001", "category": "warning",
        "severity": "warning", "title": "Test Alert", "message": "test",
        "created_at": utc_now(), "resolved": False, "resolved_at": None,
    })
    response = client.patch(f"/api/alerts/{alert_id}/resolve")
    assert response.status_code == 200
    assert response.json()["data"]["resolved"] is True
    assert client.patch("/api/alerts/UNKNOWN/resolve").status_code == 404


def test_analytics_export_csv(client):
    from app.database.repository import repository, utc_now

    repository.insert_one("sensor_readings", {
        "battery_id": "ESS-001", "timestamp": utc_now(), "temperature": 30.0,
        "voltage": 51.0, "current": 4.0, "soc": 70.0, "soh": 92.0,
        "power_kw": 0.2, "energy_kwh": 140.0,
    })
    response = client.get("/api/analytics/export", params={"report": "readings"})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "battery_id" in response.text


def test_model_and_impact_endpoints(client):
    metrics = client.get("/api/model/metrics").json()["data"]
    assert metrics["available"] is True
    assert metrics["classification"]["accuracy"] > 0.8
    assert "synthetic" in metrics["disclaimer"].lower() or "synthetic" in str(metrics["dataset"]).lower()
    impact = client.get("/api/impact").json()["data"]
    assert len(impact["sdgs"]) == 4
    assert impact["live_demonstration_context"]["monitored_units"] == 12


def test_websocket_connection(client):
    with client.websocket_connect("/ws/sensors") as websocket:
        websocket.send_text("subscribe ESS-001")
        assert websocket.receive_json()["type"] == "ack"
