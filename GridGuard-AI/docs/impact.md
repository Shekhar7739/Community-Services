# Community Impact and SDG Alignment

GridGuard AI is framed as a community-service / sustainable-technology demonstration. It shows how predictive maintenance **could** support resilient energy infrastructure while explicitly avoiding unmeasured outcome claims.

---

## SDG mapping

| SDG | Relevance in this project |
| --- | --- |
| **7 — Affordable and Clean Energy** | Reliable storage smooths renewable generation and reduces outage risk for communities. |
| **9 — Industry, Innovation and Infrastructure** | AI, IoT, WebSockets and edge computing demonstrate an upgrade path for resilient grid infrastructure. |
| **11 — Sustainable Cities and Communities** | Early fault detection improves energy availability for urban services and public facilities. |
| **12 — Responsible Consumption and Production** | SOH/RUL tracking supports repair-first decisions and better battery lifecycle planning. |

---

## Potential benefits (not measured outcomes)

- **Improve energy storage reliability** — continuous monitoring and ML detection surface problems before outages.
- **Reduce unexpected battery failures** — risk categories and anomaly alerts support early intervention.
- **Minimise maintenance costs** — priority-ranked recommendations focus technician time on units that need it.
- **Support sustainable energy infrastructure** — health trends inform capacity planning for renewable-backed microgrids and substations.
- **Reduce electronic waste** — lifecycle estimates support repair, reuse and timely—not premature—replacement.
- **Improve urban energy availability** — fleet visibility helps keep critical community services powered during peaks.

---

## Live context shown in the UI

The Community Impact page displays only counts that exist in the running system:

- monitored units from `battery_units`
- recorded sensor frames from `sensor_readings`
- open alerts from `alerts`
- maintenance recommendations from `maintenance_records`

These counts describe the **demonstration**, not real-world community outcomes.

---

## Responsible-claim boundaries

The project explicitly does **not** claim:

- measured CO₂ reductions
- measured cost savings
- measured avoided outages
- validated RUL accuracy in field conditions
- safety-certified fault protection
- reduced electronic waste in a real deployment

Field validation with real sensors, failure records, domain experts and formal auditing would be required before making any of those claims.

---

## Ethical considerations

1. **Synthetic transparency** — dataset, simulator and UI all disclose synthetic origin.
2. **Human-in-the-loop** — recommendations are advisory, not automatic control actions.
3. **Uncertainty visibility** — classifier probability, anomaly score and approximate RUL are exposed.
4. **Safety overrides** — hard threshold breaches override model output to `critical`.
5. **No surveillance or personal data** — the platform processes equipment telemetry only.

---

## Suggested community presentation flow

1. Start with the dashboard to show fleet visibility.
2. Trigger a high-temperature analysis in AI Predictions to show physical overrides.
3. Open Fault Detection to show diagnosis and corrective action.
4. Open Maintenance to show prioritised work.
5. Export a CSV from Historical Analytics to show reporting.
6. Finish on this page to discuss SDG alignment and the limits of synthetic demonstration data.
