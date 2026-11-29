# GridGuard AI

**Predictive maintenance and live monitoring for grid-scale battery energy storage systems.**

GridGuard AI is a full-stack demonstration platform combining IoT telemetry simulation, MongoDB-backed storage, trained machine-learning models, fault diagnosis, maintenance recommendations, analytics, an edge-computing simulation, and an industrial SaaS-style React dashboard.

> **Important:** All telemetry, faults, health estimates and Remaining Useful Life (RUL) values are generated from a reproducible **synthetic dataset** and a software simulator. No field measurements were collected, and no validated safety or cost claims are made.

---

## Features

| Module | What it does |
| --- | --- |
| Operations dashboard | Fleet KPIs, live trends, health distribution, recent alerts and activity |
| Live IoT monitoring | WebSocket sensor frames, per-unit selection, history charts, abnormal-condition cards |
| Battery fleet | Search, filter and sort 12 simulated units; unit detail drawer with predictions and faults |
| AI predictions | Latest Keras/sklearn predictions, held-out metrics, on-demand analysis with sensor overrides |
| Fault detection | Threshold/rate/ML anomaly rules with diagnosis and corrective actions |
| Maintenance | Priority-ranked recommendations derived from live condition, prediction and faults |
| Alerts | Live WebSocket notifications, filtering, history and resolution action |
| Historical analytics | Aggregated telemetry, fault frequency, degradation trends, monthly report, CSV exports |
| Edge computing | Local validation/classification, anomaly forwarding, heartbeat suppression, latency stats |
| Community Impact / SDG | SDG 7/9/11/12 alignment with explicit responsible-claim limits |

---

## Architecture at a glance

```
Sensor simulator (12 units)
        │  every 3 s
        ▼
FastAPI backend ──► Repository ──► MongoDB / Atlas
        │              │
        │              └─► mongomock + JSON snapshot fallback (zero setup)
        │
        ├─► Threshold + ML fault detection
        ├─► TensorFlow/Keras + sklearn inference
        ├─► Maintenance recommendation engine
        ├─► Edge gateway simulation
        └─► WebSockets: /ws/sensors, /ws/alerts, /ws/monitoring
                 │
                 ▼
React + Vite + Tailwind + Recharts dashboard
```

Detailed design notes are in [docs/architecture.md](docs/architecture.md), ML methodology in [docs/ml.md](docs/ml.md), a guided tour in [docs/demo.md](docs/demo.md), and impact framing in [docs/impact.md](docs/impact.md).

---

## Requirements

- Python 3.11+ (tested with 3.13)
- Node.js 18+ (tested with Node 24)
- Optional: MongoDB server or MongoDB Atlas URI
- No physical IoT hardware, Docker daemon or external cloud service is required

---

## Installation

### 1. Backend

```powershell
cd GridGuard-AI/backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

On macOS/Linux:

```bash
cd GridGuard-AI/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Copy the environment template if you want to configure MongoDB or simulation timing:

```powershell
Copy-Item ..\.env.example .env
```

The runtime `.env` belongs in `backend/` because the backend reads `backend/.env`. If `MONGODB_URI` is empty or unreachable, the app automatically uses an in-process `mongomock` store with a JSON snapshot at `backend/runtime/local_db_snapshot.json`.

### 2. Frontend

```powershell
cd GridGuard-AI/frontend
npm install
```

---

## Running the application

### Option A — recommended for development (hot reload)

Terminal 1 — backend:

```powershell
cd GridGuard-AI/backend
$env:TF_CPP_MIN_LOG_LEVEL="3"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Terminal 2 — frontend:

```powershell
cd GridGuard-AI/frontend
npm run dev
```

Open **http://localhost:5173**. Vite proxies `/api` and `/ws` to port 8000.

### Option B — single origin from FastAPI

```powershell
cd GridGuard-AI/frontend
npm run build

cd ..\backend
$env:TF_CPP_MIN_LOG_LEVEL="3"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. The backend detects `frontend/dist` at startup and serves it with API/WebSocket traffic on the same origin. Restart the backend after building the frontend if it was already running.

Interactive API documentation is available at **http://127.0.0.1:8000/docs**.

---

## Deploying to Render

The backend is a Python web service. Use these settings (also captured in [`render.yaml`](render.yaml)):

| Setting | Value |
| --- | --- |
| Root Directory | `backend` |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| Health Check Path | `/api/health` |

Set these **Render Environment Variables** (they are also declared in `render.yaml`):

| Variable | Value |
| --- | --- |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173,https://community-services-tau.vercel.app` |
| `CORS_ORIGIN_REGEX` | `^https://community-services-[A-Za-z0-9-]+\.vercel\.app$` |
| `SIMULATION_ENABLED` | `true` |
| `SENSOR_INTERVAL_SECONDS` | `3.0` |

The production SPA origin is always allowed by the application even if an older `CORS_ORIGINS` override is present, but keeping the dashboard value in sync avoids confusion. Changing environment variables requires a redeploy.

Do **not** use `gunicorn app:app`: `gunicorn` is not a dependency, and the FastAPI instance lives in `app.main`, not in the `app` package root.

To apply the checked-in configuration to an existing service, sync the Blueprint and ensure the `name` in `render.yaml` matches the Render service name. Alternatively, paste the Start Command above into the service's Settings page and redeploy.

---

## Production deployment

| Component | URL / platform |
| --- | --- |
| Frontend | https://community-services-tau.vercel.app |
| Backend API | https://community-services-ohos.onrender.com |
| Health check | https://community-services-ohos.onrender.com/api/health |

### Vercel (frontend)

| Setting | Value |
| --- | --- |
| Repository | `Shekhar7739/Community-Services` |
| Branch | `main` |
| Root Directory | `GridGuard-AI/frontend` |
| Framework Preset | Vite |
| Build Command | `npm run build` |
| Output Directory | `dist` |
| Install Command | `npm install` |

Set these **Vercel Environment Variables** for Production (and Preview if previews should talk to the same backend):

| Variable | Value |
| --- | --- |
| `VITE_API_URL` | `https://community-services-ohos.onrender.com` |
| `VITE_WS_URL` | `wss://community-services-ohos.onrender.com` |

Do not append `/api` or `/ws`; the client adds those paths. Vite inlines these at build time, so **redeploy after changing them**. The values are also used to derive a safe `wss://` URL automatically if `VITE_WS_URL` is omitted.

`frontend/vercel.json` rewrites unknown paths to `index.html` so direct navigation to routes such as `/monitoring` works with React Router.

### Render (backend) networking

The backend allows these browser origins by default:

- `http://localhost:5173`
- `http://127.0.0.1:5173`
- `https://community-services-tau.vercel.app`
- Vercel preview hosts matching `https://community-services-*.vercel.app`

The production Vercel origin is injected unconditionally, so an older `CORS_ORIGINS` override on Render cannot remove it. Other origins can be added with `CORS_ORIGINS`, and preview hosts with `CORS_ORIGIN_REGEX`. Do not enable credentials: the application has no cookie-based session. Allowed methods are `GET`, `POST`, `PATCH` and `OPTIONS`; allowed headers are `Content-Type`, `Authorization` and `X-Requested-With`.

### Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Every page shows `Network Error` | Backend CORS does not allow the Vercel origin | Check the preflight: `curl -i -X OPTIONS -H 'Origin: https://community-services-tau.vercel.app' -H 'Access-Control-Request-Method: GET' https://community-services-ohos.onrender.com/api/health`. It must return `access-control-allow-origin`, not `Disallowed CORS origin`. If it does not, redeploy the backend with the current code. |
| First request after inactivity is slow or times out | Render free instance is asleep | The client retries idempotent GETs with backoff and the header shows `Waking backend…`. Manually opening `/api/health` also wakes it. |
| Header shows `Stream offline` | WebSocket could not connect | Confirm `VITE_WS_URL` is `wss://…` (never `ws://` from an HTTPS page) and that Render is awake. WebSocket paths are `/ws/sensors`, `/ws/alerts`, `/ws/monitoring`. |
| Refreshing `/monitoring` returns 404 | SPA rewrite missing | Keep `frontend/vercel.json` in the deployed root directory. |
| Data loads locally but not on Vercel | Build-time env vars missing | Set `VITE_API_URL` / `VITE_WS_URL`, then rebuild. Vite does not read them at runtime. |
| Mixed-content warnings | Plain `ws://` or `http://` from HTTPS page | Use `wss://` / `https://`; the client upgrades automatically when possible. |

---

## Configuration

Key variables (see [`.env.example`](.env.example) and [`backend/.env.example`](backend/.env.example)):

| Variable | Default | Purpose |
| --- | --- | --- |
| `MONGODB_URI` | empty | MongoDB/Atlas connection string; empty means local fallback |
| `MONGODB_DB` | `gridguard_ai` | Database name |
| `FORCE_LOCAL_DB` | `false` | Force the local store even if a URI is set |
| `SIMULATION_ENABLED` | `true` | Start the background IoT simulator |
| `SENSOR_INTERVAL_SECONDS` | `3.0` | Simulated telemetry interval |
| `SIMULATION_SEED` | `20261124` | Reproducible simulator/dataset seed |
| `CORS_ORIGINS` | localhost + production Vercel origin | Comma-separated browser origins; the production SPA origin is always allowed even when overridden |
| `CORS_ORIGIN_REGEX` | `^https://community-services-[A-Za-z0-9-]+\.vercel\.app$` | Optional regex for Vercel preview deployments |
| `VITE_API_URL` | unset locally / Render URL in production | Frontend API origin; dev proxy is used when unset locally |
| `VITE_WS_URL` | unset locally / `wss://` Render URL in production | Frontend WebSocket origin; derived from `VITE_API_URL` when omitted |

The seeded demo user is `admin` / `GridGuard2026!` (PBKDF2 hash). It is for demonstration only; no authentication endpoints are implemented.

---

## Retraining the models

Trained artifacts are committed in `backend/trained_models/`, so training is not required for normal startup. Production pins Python 3.13 (`runtime.txt`) and the exact ML stack in `backend/requirements.txt` to the versions used to train those artifacts; do not relax those pins without retraining and recommitting the models. To regenerate the dataset and all models:

```powershell
cd GridGuard-AI/backend
python train_model.py
```

This writes `datasets/battery_telemetry_synthetic.csv`, a 240-row sample, and the Keras/joblib artifacts plus `trained_models/metrics.json`. Current held-out results:

| Target/model | MAE | RMSE | R² |
| --- | ---: | ---: | ---: |
| SOH — Keras MLP | 2.6023 | 3.2126 | 0.9335 |
| RUL — Keras MLP | 240.17 | 288.05 | 0.7980 |
| Degradation — Keras MLP | 0.00139 | 0.00244 | 0.8637 |
| Condition classifier | accuracy 0.9741 | F1 0.9741 | — |
| Edge decision tree | accuracy 0.9741 | F1 0.9741 | — |

See [docs/ml.md](docs/ml.md) for the full methodology and disclaimer.

---

## Tests

```powershell
cd GridGuard-AI/backend
$env:TF_CPP_MIN_LOG_LEVEL="3"
python -m pytest tests -q
```

Latest result: **20 passed**. Coverage includes API endpoints, repository/fallback behaviour, dataset reproducibility, real model loading, sensor validation, fault rules, edge filtering and simulator persistence.

Frontend production build:

```powershell
cd GridGuard-AI/frontend
npm run build
```

---

## API summary

All REST responses use `{ "status": "success", "data": ... }`; errors use `{ "status": "error", "error": { ... } }`.

| Group | Endpoints |
| --- | --- |
| Health | `GET /api/health`, `GET /api/config` |
| Dashboard | `GET /api/dashboard/overview` |
| Fleet | `GET /api/batteries`, `GET /api/batteries/{id}`, `GET /api/batteries/{id}/history` |
| Sensors | `GET /api/sensors/latest`, `GET /api/sensors/history/{id}`, `GET /api/sensors/status` |
| Predictions | `GET /api/predictions`, `GET /api/predictions/{id}`, `POST /api/predictions/analyze` |
| Faults | `GET /api/faults`, `GET /api/faults/stats` |
| Alerts | `GET /api/alerts`, `GET /api/alerts/stats`, `PATCH /api/alerts/{id}/resolve` |
| Maintenance | `GET /api/maintenance`, `GET /api/maintenance/summary` |
| Analytics | `GET /api/analytics`, `GET /api/analytics/export?report=...` |
| Edge | `GET /api/edge/status`, `GET /api/edge/logs` |
| Models | `GET /api/model/metrics`, `GET /api/model/info` |
| Impact | `GET /api/impact` |

WebSockets:

- `/ws/sensors` — `sensor_batch` frames with reading, prediction and fault context
- `/ws/alerts` — `alert_batch` frames for live notifications
- `/ws/monitoring` — combined operational events

CSV exports support `readings`, `faults`, `maintenance`, `predictions` and `monthly`.

---

## Technology stack

**Frontend:** React 18, Vite 6, Tailwind CSS 3, Recharts, Lucide icons, Axios, React Router, dark/light theme.

**Backend:** Python, FastAPI, Uvicorn, Pydantic Settings, PyMongo, Motor, mongomock, WebSockets.

**ML:** TensorFlow/Keras regressors, scikit-learn RandomForest classifier/anomaly detector/fallback regressors, DecisionTree edge model, Joblib artifacts.

**Data:** reproducible 6,480-record physics-informed synthetic dataset with grouped train/test split.

---

## Future hardware integration

The simulator writes the same normalized reading schema that a real MQTT/HTTP gateway would publish:

```json
{
  "battery_id": "ESS-001",
  "temperature": 31.5,
  "voltage": 51.2,
  "current": 12.0,
  "soc": 70.0,
  "soh": 92.0,
  "charging_cycles": 400,
  "operating_hours": 12000,
  "nominal_capacity_kwh": 220.0,
  "nominal_voltage_v": 51.2
}
```

An ESP32/Arduino/Raspberry Pi client can replace the simulator by posting this schema to the ingestion path or forwarding it through MQTT-to-HTTP bridging. The edge processor is hardware-agnostic and already models local filtering before cloud synchronization.

---

## Project structure

```
GridGuard-AI/
├── backend/
│   ├── app/
│   │   ├── api/            # REST routers
│   │   ├── database/       # Repository, MongoDB + fallback
│   │   ├── edge/           # Edge gateway simulation
│   │   ├── iot/            # Sensor simulator and WebSocket broadcasts
│   │   ├── ml/             # Dataset, preprocessing, inference
│   │   ├── models/         # Fleet seeding and recommendation engine
│   │   ├── services/       # Fault detection and validation
│   │   ├── config.py
│   │   └── main.py
│   ├── datasets/           # Full + sample synthetic CSV
│   ├── tests/              # 20 pytest tests
│   ├── trained_models/     # Keras/joblib artifacts + metrics.json
│   ├── runtime/            # Local DB snapshot (generated)
│   └── train_model.py
├── frontend/
│   └── src/
│       ├── charts/, components/, context/, hooks/
│       ├── layouts/, pages/, services/
│       └── main.jsx, App.jsx, index.css
├── docs/
└── README.md
```

---

## Safety and data disclaimer

This project is an educational/community-service demonstration. Synthetic relationships are intentionally simplified, models are not field-validated, and the UI labels RUL as approximate. Do **not** use GridGuard AI for safety-critical protection, warranty decisions or real dispatch control without sensor calibration, historical failure labels, domain review and formal validation.

---

## License

Released under the [MIT License](../LICENSE). Copyright (c) 2026 Shekhar7739.
