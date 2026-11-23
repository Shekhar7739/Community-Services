# Machine Learning Methodology

## Synthetic dataset

`backend/train_model.py` calls `generate_dataset()` from `app/ml/dataset.py`:

- **24 battery units × 270 steps = 6,480 records**
- Fixed seed `20261124` (override with `SIMULATION_SEED`)
- Hourly timestamps spanning the fleet without unit overlap in time
- Sparse sensor dropouts injected into temperature/current/voltage to exercise imputation
- A 240-row sample is exported to `datasets/battery_telemetry_sample.csv`

Physics-informed relationships:

| Relationship | Implementation |
| --- | --- |
| Aging raises resistance | `resistance_factor = 1 + max(0, 100 - SOH) / 55` |
| Current causes heat | heat target includes `7.5 × (I/I_nominal)² × resistance` |
| Hot operation accelerates degradation | Arrhenius-like term `0.0065 × exp(0.05 × (T - 25))` |
| Deep discharge and high C-rate add wear | explicit penalty terms |
| Voltage sag follows OCV and IR drop | `OCV - 0.9 × resistance × (I/I_nominal)` |
| RUL follows observed degradation | `(SOH - 70) / degradation`, clipped to `[0, 1600]` days |
| Faults are contiguous episodes | injected windows for overheating/overvoltage/rapid degradation |
| Dropouts are imputed | `SimpleImputer(strategy="median")` fitted on training data only |

Condition labels (`healthy`, `warning`, `critical`) are derived from hard physical thresholds, never from a random label generator.

> The dataset is reproducible demonstration data, not field measurements.

---

## Leakage-safe split

```python
splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=seed)
train_idx, test_idx = next(splitter.split(framed, groups=framed["battery_id"]))
```

- Split is by `battery_id`: no unit appears in both train and test.
- Result: 4,967 training and 1,313 test rows after lag-windowing (6,280 usable rows).
- Imputer, scaler and label encoder are fitted on training data only.
- Lag features use past values only (`shift(1/3/6)`), so future readings never leak into a row.

---

## Features

21 numeric features are used by the main models:

- Current values: `temperature`, `voltage`, `current`, `state_of_charge`, `charging_cycles`, `operating_hours`
- Lagged values at 1, 3 and 6 steps for: `temperature`, `voltage`, `current`, `state_of_charge`, `state_of_health`

At inference time, missing history falls back to the current reading, allowing immediate prediction for a newly connected unit.

---

## Models

| Model | Library | Purpose |
| --- | --- | --- |
| SOH regressor | TensorFlow/Keras MLP (96→48→1) | Predict state of health (%) |
| RUL regressor | TensorFlow/Keras MLP | Predict remaining useful life (days) |
| Degradation regressor | TensorFlow/Keras MLP | Predict per-step degradation rate |
| Fault classifier | RandomForestClassifier | Assign `healthy`/`warning`/`critical` |
| Anomaly detector | IsolationForest | Score deviation from healthy training records |
| Fallback regressors | RandomForestRegressor | Used if TensorFlow is unavailable |
| Edge model | DecisionTreeClassifier (depth 6) | Fast local classification on gateway |

Targets are raw-scaled for training stability; means/standard deviations are saved in `preprocessor.joblib` and reversed at inference. Keras models are saved as `.keras`; sklearn/joblib artifacts are saved alongside `metrics.json`.

### Edge feature selection

The edge model uses five features:

```
temperature, voltage, current, state_of_charge, state_of_health_lag1
```

The health proxy is critical: earlier experiments with electrical readings alone produced 42.8% accuracy; including live SOH raised held-out accuracy to 97.4%. The `state_of_charge`/`state_of_health_lag1` fallback uses the current reading when no history exists.

---

## Held-out results

From `backend/trained_models/metrics.json` (test set, grouped split):

| Target | MAE | RMSE | R² |
| --- | ---: | ---: | ---: |
| SOH | 2.6023 | 3.2126 | 0.9335 |
| RUL | 240.17 | 288.05 | 0.7980 |
| Degradation | 0.00139 | 0.00244 | 0.8637 |

| Classifier | Value |
| --- | ---: |
| Accuracy | 0.9741 |
| Precision | 0.9754 |
| Recall | 0.9741 |
| F1 | 0.9741 |

| Edge model | Value |
| --- | ---: |
| Accuracy | 0.9741 |
| F1 | 0.9741 |

These numbers describe performance on synthetic held-out data only. They are **not** validated industrial performance.

---

## Inference safeguards

1. Shared imputer/scaler is loaded from the training run.
2. `PredictionService.build_feature_row()` enforces exact feature order.
3. Physical overrides force `critical` when temperature ≥45 °C, SOH estimate ≤60%, or voltage breaches ±10–13% of nominal.
4. Classifier probability and IsolationForest score are returned for transparency.
5. RUL is always displayed as approximate in the UI and flagged with `rul_is_approximation` in maintenance records.
6. `model_source` tells users whether Keras or sklearn produced the regression.

---

## Fault detection rules

`detect_faults()` runs before and after ML inference:

- Threshold: overheating, overvoltage, undervoltage, overcurrent, low capacity.
- Rate check: rapid temperature/voltage changes versus recent history.
- ML: classifier condition and anomaly score.
- Sensor diagnostics: drift/capacity loss classification.

Each fault record includes `category`, `severity`, `source`, `sensor_values`, `possible_cause` and `recommended_action`.

---

## Reproducing training

```powershell
cd GridGuard-AI/backend
pip install -r requirements.txt
python train_model.py
python -m pytest tests -q
```

Training prints metrics and overwrites artifacts. The simulator uses the already-trained artifacts by default; it does not train on startup.

---

## Known limitations and next steps

- Synthetic physics is simplified compared with electrochemical models.
- No real failure labels, warranty claims or field calibration data exist.
- RUL error is largest for units near end of life because the bounded target clips extreme values.
- A production system needs sensor calibration, drift correction, versioned retraining pipelines, field A/B validation and human review of maintenance actions.
