"""Edge computing simulation API."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import ok
from app.database.repository import repository
from app.edge.processor import edge_processor
from app.iot.simulator import simulator

router = APIRouter(prefix="/edge", tags=["edge"])


@router.get("/status")
def status() -> dict[str, Any]:
    return ok({
        **edge_processor.status(),
        "simulator": simulator.status(),
        "comparison": {
            "edge_processing": [
                "Runs on the local gateway within milliseconds",
                "Validates sensor ranges and threshold violations immediately",
                "Executes a compact trained DecisionTree classifier",
                "Transmits only anomalies and periodic heartbeat frames",
                "Continues local monitoring during cloud outages",
            ],
            "cloud_processing": [
                "Stores full historical telemetry in MongoDB",
                "Runs the heavier TensorFlow/Keras regression models",
                "Builds fleet-wide analytics, alerts and reports",
                "Coordinates maintenance planning across sites",
            ],
        },
    })


@router.get("/logs")
def logs(limit: int = 50) -> dict[str, Any]:
    entries = repository.find("edge_device_logs", sort={"timestamp": -1}, limit=limit)
    return ok(entries, {"count": len(entries)})
