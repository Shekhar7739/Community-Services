"""Community impact / SDG content (no unmeasured environmental claims)."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import ok
from app.database.repository import repository

router = APIRouter(prefix="/impact", tags=["impact"])


IMPACT_DATA = {
    "sdgs": [
        {
            "goal": 7,
            "title": "Affordable and Clean Energy",
            "relevance": "Reliable energy storage smooths renewable generation and reduces outage risk for communities.",
        },
        {
            "goal": 9,
            "title": "Industry, Innovation and Infrastructure",
            "relevance": "AI, IoT and edge computing demonstrate an upgrade path for resilient grid infrastructure.",
        },
        {
            "goal": 11,
            "title": "Sustainable Cities and Communities",
            "relevance": "Early fault detection improves energy availability for urban services and public facilities.",
        },
        {
            "goal": 12,
            "title": "Responsible Consumption and Production",
            "relevance": "SOH and RUL tracking supports repair-first decisions and better battery lifecycle planning.",
        },
    ],
    "benefits": [
        {
            "title": "Improve energy storage reliability",
            "description": "Continuous sensor monitoring and ML fault detection surface problems before they become outages.",
        },
        {
            "title": "Reduce unexpected battery failures",
            "description": "Risk categories and anomaly alerts help operators intervene during the earliest warning stage.",
        },
        {
            "title": "Minimise maintenance costs",
            "description": "Priority-ranked recommendations focus technician time on units that actually need attention.",
        },
        {
            "title": "Support sustainable energy infrastructure",
            "description": "Health trends inform capacity planning for renewable-backed microgrids and substations.",
        },
        {
            "title": "Reduce electronic waste",
            "description": "Accurate lifecycle estimates support reuse, repurposing and timely—not premature—replacement.",
        },
        {
            "title": "Improve urban energy availability",
            "description": "Fleet-level visibility helps keep critical community services powered during demand peaks.",
        },
    ],
    "limitations": [
        "All telemetry and model results in this demonstration are synthetic.",
        "No measured CO2 savings, cost savings or avoided outages are claimed.",
        "Field validation with real sensors and maintenance records is required before operational use.",
        "RUL and SOH estimates are approximations, not guarantees.",
    ],
}


@router.get("")
def impact() -> dict[str, Any]:
    live_context = {
        "monitored_units": repository.count_documents("battery_units"),
        "recorded_sensor_frames": repository.count_documents("sensor_readings"),
        "open_alerts": repository.count_documents("alerts", {"resolved": False}),
        "maintenance_recommendations": repository.count_documents("maintenance_records"),
    }
    return ok({**IMPACT_DATA, "live_demonstration_context": live_context})
