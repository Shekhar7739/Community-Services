# Architecture

## Design goals

1. **Runs anywhere** — no MongoDB server, Docker daemon or hardware is needed for a complete demo.
2. **One source of truth** — every dashboard number comes from the backend/database/stream, not from frontend fixtures.
3. **Real models** — trained Keras and scikit-learn artifacts are loaded at runtime.
4. **Hardware-ready** — the simulator emits a stable sensor JSON schema that a real gateway can reproduce.
5. **Responsible** — synthetic data and approximate RUL are disclosed in the UI and API.

---

## System view

```
                       ┌──────────────────────────────┐
                       │ React 18 dashboard (Vite)    │
                       │ Tailwind · Recharts · Axios  │
                       └───────────┬──────────────────┘
                       REST /api   │   WebSocket /ws/*
                                   ▼
┌──────────────────────────────────────────────────────────────────┐
│ FastAPI application (backend/app/main.py)                        │
│                                                                  │
│  routers: dashboard sensors predictions faults alerts            │
│           maintenance analytics batteries edge impact model       │
│                                                                  │
│  lifespan: connect DB → seed fleet → load models → start simulator│
└───────────┬───────────────────────────┬──────────────────────────┘
            │                           │
            ▼                           ▼
┌──────────────────────┐    ┌──────────────────────────────────────┐
│ DatabaseRepository   │    │ Processing pipeline                  │
│ MongoDB / Atlas      │    │ validate → predict → detect faults   │
│ or mongomock + JSON  │    │ → edge filter → alert → recommend    │
└──────────────────────┘    └──────────────────────────────────────┘
                                       │
                                       ▼
                         ┌──────────────────────────────┐
                         │ Keras + sklearn artifacts    │
                         │ trained_models/              │
                         └──────────────────────────────┘
```

---

## Backend layers

### `app/main.py`
- Creates the FastAPI app with CORS from `CORS_ORIGINS`.
- Mounts all routers under `/api`.
- Defines three WebSocket channels and subscribes connection managers.
- Uses a lifespan context to initialize the fleet, load models and start/stop the simulator.
- Serves `frontend/dist` when that directory exists, including SPA fallback to `index.html`.

### `app/config.py`
- Pydantic Settings reads environment variables and `backend/.env`.
- Exposes paths for datasets, models and runtime state.
- `ml_artifacts_present` prevents unnecessary retraining at startup.

### `app/database/repository.py`
- One thread-safe `DatabaseRepository` singleton.
- If `MONGODB_URI` is configured and reachable, uses PyMongo with index creation.
- Otherwise uses `mongomock.MongoClient`; `flush()` persists a JSON snapshot to `backend/runtime/local_db_snapshot.json`.
- Collections: `battery_units`, `sensor_readings`, `predictions`, `fault_logs`, `maintenance_records`, `alerts`, `edge_device_logs`, `users`.
- All writes go through the repository so switching backends requires no application changes.

### `app/iot/simulator.py`
- Seeds 12 units (`ESS-001`–`ESS-012`) with capacity, voltage, age, location and stress parameters.
- Every `SENSOR_INTERVAL_SECONDS` generates a physics-informed frame:
  - load profile → current → resistive heat → temperature → OCV/voltage sag → SOC integration → degradation/SOH.
  - occasional injected faults (overheating, overvoltage, undervoltage, overcurrent, sensor drift).
- Processes each frame through validation, inference, fault detection, edge processing, alerting and recommendation.
- Maintains per-unit bounded history and broadcasts WebSocket batches.

### `app/ml/`
- `dataset.py` — reproducible synthetic generator and lag features.
- `inference.py` — loads shared preprocessing, Keras regressors, classifier, anomaly detector and fallbacks; builds a 21-feature temporal row; applies physical safety overrides.
- `train_model.py` — end-to-end training and metrics export.

### `app/services/fault_detection.py`
- Hard threshold rules (temperature, voltage, current, capacity/SOC).
- Rate-of-change checks against recent history.
- ML anomaly-score and classifier assimilation.
- Returns diagnosis fields: `category`, `severity`, `possible_cause`, `recommended_action`.

### `app/models/fleet.py`
- Fleet seed data and `build_recommendation()`, which maps condition, prediction and faults to maintenance priority/action/timeline.

### `app/edge/processor.py`
- Simulates an edge gateway (`EDGE-GW-01`).
- Reuses the shared scaler and a compact 5-input DecisionTree model.
- Local condition + threshold violations determine whether a frame is an anomaly.
- Only anomalies and every 10th heartbeat are transmitted; other frames are suppressed locally.
- Logs decision, reason and latency to `edge_device_logs`.

---

## Request/data flow

### Startup
1. `Settings` loads `.env` or defaults.
2. `DatabaseRepository._connect()` chooses MongoDB or local fallback and creates indexes.
3. `seed_database()` inserts the demo fleet and user if absent.
4. `PredictionService` loads artifacts lazily on first prediction; metrics endpoint forces the load.
5. If `SIMULATION_ENABLED=true`, the simulator starts its async loop.

### One sensor frame
1. Simulator produces a reading with stable schema.
2. `sensor_validation()` rejects impossible/NaN-critical values.
3. `PredictionService.predict()` returns SOH/RUL/degradation/risk/priority.
4. `detect_faults()` combines thresholds, history deltas and ML signals.
5. `edge_processor.process()` validates and classifies locally; decision is logged.
6. Repository writes reading, prediction, fault records, recommendation and possibly alert.
7. WebSocket managers broadcast sensor and alert batches.
8. Frontend stores live frames in context and refreshes API-driven pages.

---

## WebSocket contract

All frames are JSON. The frontend reconnects automatically with backoff.

**Sensor channel** (`/ws/sensors`)

```json
{
  "type": "sensor_batch",
  "timestamp": "2026-11-24T01:00:00+00:00",
  "frames": [
    {
      "reading": { "battery_id": "ESS-001", "temperature": 31.5, "voltage": 51.2 },
      "prediction": { "risk_category": "Healthy", "predicted_soh": 92.1 },
      "faults": [],
      "edge": { "anomaly": false, "reason": "local-only" }
    }
  ]
}
```

**Alert channel** (`/ws/alerts`)

```json
{
  "type": "alert_batch",
  "timestamp": "2026-11-24T01:00:00+00:00",
  "alerts": [
    { "fault": { "battery_id": "ESS-011", "severity": "critical" } }
  ]
}
```

**Monitoring channel** (`/ws/monitoring`) carries combined operational events. Clients may send a text subscription such as `subscribe ESS-001` and receive an `ack`.

---

## Frontend structure

- `src/context/AppContext.jsx` — theme, sidebar, WebSocket lifecycle, live readings/alerts, refresh key.
- `src/services/api.js` — Axios instance, response unwrapping, typed endpoint helpers, CSV blob download.
- `src/hooks/useApi.js` — loading/error/refresh state for every page.
- `src/charts/charts.jsx` — themed Recharts wrappers.
- `src/components/ui.jsx` — panels, KPI cards, badges, states, headers, disclaimers.
- `src/layouts/AppLayout.jsx` — responsive sidebar/topbar with theme and connection status.
- `src/pages/*` — ten functional pages wired to real endpoints.

No page contains fixture statistics. Values rendered in KPIs, tables, charts and detail drawers are fetched from the API or stream.

---

## Persistence and failure behaviour

| Condition | Behaviour |
| --- | --- |
| MongoDB URI set and reachable | Uses MongoDB; indexes created automatically |
| MongoDB URI absent/unreachable | Uses mongomock; JSON snapshot restored on start |
| ML artifacts missing | API reports unavailable metrics; heuristic clearly labelled as untrained |
| Keras import fails | sklearn fallback regressors are used and surfaced in `model_source` |
| WebSocket disconnected | Frontend reconnects; REST data remains available |
| Invalid sensor frame | Logged and rejected before any derived writes |
| Frontend build absent | Backend still serves the complete API; Vite dev server can be used |

---

## Extending to real hardware

A real gateway should publish the simulator's reading schema. Suggested paths:

- **ESP32/Arduino** → HTTPS POST to an ingestion endpoint using the same JSON keys.
- **Raspberry Pi** → local MQTT broker → HTTP bridge → FastAPI; run the edge processor on-device.
- Add device authentication, TLS, per-device API keys and firmware signing before field deployment.

The repository, inference and alerting layers need no change; only the source of frames changes.
