"""ML, fault detection, edge and sensor-processing tests."""
from __future__ import annotations

import numpy as np

from app.edge.processor import edge_processor
from app.ml.dataset import add_lag_features, generate_dataset, load_dataset
from app.ml.inference import prediction_service
from app.services.fault_detection import detect_faults, sensor_validation


def test_dataset_reproducible_and_realistic():
    first = generate_dataset(n_units=4, steps_per_unit=60, seed=42)
    second = generate_dataset(n_units=4, steps_per_unit=60, seed=42)
    assert len(first) == 240
    assert first.equals(second)
    expected = {"battery_id", "timestamp", "temperature", "voltage", "current",
                "state_of_charge", "state_of_health", "charging_cycles",
                "operating_hours", "capacity", "degradation_rate", "fault_type",
                "remaining_useful_life"}
    assert expected.issubset(set(first.columns))
    assert first["state_of_health"].between(35, 100).all()
    assert first["remaining_useful_life"].between(0, 1600).all()
    # Dropout injection is probabilistic; verify it on the saved 6,480-row dataset.
    assert load_dataset()[["temperature", "voltage", "current"]].isna().sum().sum() > 0
    framed = add_lag_features(first)
    assert len(framed) < len(first)
    assert "state_of_health_lag6" in framed.columns


def test_prediction_service_loads_real_models(sample_reading):
    assert prediction_service.ready is True
    prediction = prediction_service.predict(sample_reading, [])
    assert prediction["model_source"].startswith("TensorFlow/Keras")
    assert 0 < prediction["predicted_soh"] <= 100
    assert prediction["rul_days"] >= 0
    assert prediction["risk_category"] in ("Healthy", "Warning", "Critical")
    assert "failure_probability" in prediction
    row = prediction_service.build_feature_row(sample_reading, [])
    assert len(row) == 21
    assert np.isfinite(list(row.values())).all()


def test_sensor_validation(sample_reading):
    assert sensor_validation(sample_reading)["valid"] is True
    broken = {**sample_reading, "temperature": 500, "soc": None}
    result = sensor_validation(broken)
    assert result["valid"] is False
    assert any("temperature" in error for error in result["errors"])
    assert any("soc" in error for error in result["errors"])


def test_threshold_fault_detection(sample_reading):
    assert detect_faults(sample_reading) == []

    overheating = {**sample_reading, "temperature": 49.0}
    faults = detect_faults(overheating)
    assert any(fault["category"] == "battery_overheating" and fault["severity"] == "critical" for fault in faults)

    overvoltage = {**sample_reading, "voltage": 60.0}
    faults = detect_faults(overvoltage)
    assert any(fault["category"] == "overvoltage" for fault in faults)

    sensor_spike = {**sample_reading, "temperature": 35.0}
    faults = detect_faults(sensor_spike, history=[{**sample_reading, "temperature": 25.0}])
    assert any(fault["category"] == "sensor_anomaly" for fault in faults)


def test_edge_processing_suppresses_normal_frames(sample_reading):
    before = edge_processor._counters["readings_processed"]
    for index in range(20):
        reading = {**sample_reading, "reading_id": f"RDG-{index}", "temperature": 29.0 + index * 0.01}
        log = edge_processor.process(reading)
        assert log["processing_latency_ms"] >= 0
        assert isinstance(log["cloud_sync"], bool)
    processed = edge_processor._counters["readings_processed"] - before
    assert processed == 20
    assert edge_processor._counters["transmissions_suppressed"] > 0
    assert edge_processor.status()["model_loaded"] is True


def test_simulator_processes_frames(sample_reading):
    """Processing a simulated frame writes all derived collections."""
    from app.database.repository import repository
    from app.iot.simulator import simulator

    simulator.initialize()
    frame = simulator.process_reading(sample_reading)
    assert frame is not None
    assert repository.count_documents("sensor_readings", {"battery_id": "ESS-001"}) == 1
    assert repository.count_documents("predictions", {"battery_id": "ESS-001"}) == 1
    assert repository.count_documents("edge_device_logs") == 1
    battery = repository.find_one("battery_units", {"battery_id": "ESS-001"})
    assert battery["temperature"] == 31.5
    assert battery["status"] in ("healthy", "warning", "critical")
