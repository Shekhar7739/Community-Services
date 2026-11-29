"""GridGuard AI FastAPI application entry point."""
from __future__ import annotations

import asyncio
import logging
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import (
    alerts,
    analytics,
    batteries,
    dashboard,
    edge,
    faults,
    impact,
    maintenance,
    model,
    predictions,
    sensors,
    system,
)
from app.config import settings
from app.database.repository import repository
from app.iot.simulator import simulator
from app.websocket.manager import websocket_endpoint

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("gridguard")


async def _ensure_models() -> None:
    if settings.ml_artifacts_present:
        return
    logger.warning("ML artifacts missing - training models on first startup")
    try:
        from train_model import main as train

        await asyncio.to_thread(train)
    except Exception as exc:  # pragma: no cover - startup resilience
        logger.error("Automatic model training failed: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.models.fleet import seed_database

    seed_database()
    await _ensure_models()
    if settings.simulation_enabled:
        await simulator.start()
    logger.info("GridGuard AI backend ready (%s)", repository.connection_info)
    yield
    await simulator.stop()
    if repository.backend == "local":
        repository.flush()


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Real-time predictive maintenance for energy storage systems in smart grids.",
    lifespan=lifespan,
)

# The frontend is a browser SPA on Vercel. There is no cookie-based session,
# so credentials are intentionally disabled. Only the verbs the app actually
# uses are allowed; Content-Type is required by the JSON client.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=settings.cors_origin_regex,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Requested-With"],
)

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={"status": "error", "error": {"message": "Invalid request", "details": exc.errors()}},
    )


@app.exception_handler(Exception)
async def unhandled_exception(request: Request, exc: Exception) -> JSONResponse:
    error_id = uuid.uuid4().hex[:8]
    logger.exception("Unhandled error %s on %s: %s", error_id, request.url.path, exc)
    error: dict[str, object] = {
        "message": "Internal server error",
        "error_id": error_id,
    }
    # Development deployments return the exception class/message so a
    # failed integration can be diagnosed without dashboard log access.
    if settings.environment.lower() != "production":
        error["detail"] = f"{type(exc).__name__}: {exc}"
    return JSONResponse(
        status_code=500,
        content={"status": "error", "error": error},
    )


for router in (
    system.router, dashboard.router, batteries.router, sensors.router,
    predictions.router, faults.router, alerts.router, maintenance.router,
    analytics.router, edge.router, model.router, impact.router,
):
    app.include_router(router, prefix=settings.api_prefix)


@app.websocket("/ws/sensors")
async def ws_sensors(websocket: WebSocket) -> None:
    await websocket_endpoint(websocket, "sensors")


@app.websocket("/ws/alerts")
async def ws_alerts(websocket: WebSocket) -> None:
    await websocket_endpoint(websocket, "alerts")


@app.websocket("/ws/monitoring")
async def ws_monitoring(websocket: WebSocket) -> None:
    await websocket_endpoint(websocket, "monitoring")


# Optional: serve a production frontend build from the same origin.
# Check the assets directory too: Vite removes/recreates it during a build,
# and mounting a missing directory makes the whole app fail to import.
frontend_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
assets_dir = frontend_dist / "assets"
if frontend_dist.is_dir() and assets_dir.is_dir():
    from fastapi.staticfiles import StaticFiles

    app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    from fastapi.responses import FileResponse

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str) -> FileResponse:
        target = frontend_dist / full_path
        return FileResponse(target if target.is_file() else frontend_dist / "index.html")
