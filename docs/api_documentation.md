# SENTINEL AI — REST & WebSocket API Reference

Interactive Swagger documentation is automatically served by FastAPI at `http://127.0.0.1:8000/docs`.

## Core Endpoints
- `GET /api/health` — System health, SQLite connection, loaded model version, simulation state.
- `GET /api/dashboard/overview` — Aggregated KPIs, traffic trends, attack/severity/protocol distributions, top suspicious sources, recent alerts, and progression cases.
- `GET /api/datasets` — Inventory of authentic dataset status, replay files, and training status.
- `POST /api/datasets/extract` — Safely extracts local dataset ZIP archives.
- `GET /api/datasets/inspect` — Inspects CSV counts, missing/infinite values, duplicates, and label distribution.
- `POST /api/datasets/upload` & `POST /api/datasets/validate` — Validated CSV/ZIP upload and schema check.
- `POST /api/datasets/train` & `GET /api/datasets/training-status` — Triggers background training and tracks progress.
- `POST /api/predict` & `POST /api/predict/batch` — Single JSON flow and batch CSV classification.
- `GET /api/predictions/history` — Recent classification audit log.
- `POST /api/simulation/start|pause|resume|stop|reset|speed` & `GET /api/simulation/status` — Controls chronological `SIMULATED_DATA_REPLAY`.
- `GET /api/alerts`, `GET /api/alerts/export`, `GET /api/alerts/{alert_id}`, `PATCH /api/alerts/{alert_id}` — Alert management & CSV export.
- `GET /api/progression`, `GET /api/progression/{case_id}` — Temporal attack progression cases and timelines.
- `GET /api/intelligence/mitre|capec|cve` — Threat intelligence queries.
- `GET /api/model/performance`, `GET /api/model/comparison`, `GET /api/model/report/download` — Evaluation metrics, confusion matrices, and downloadable JSON report.
- `WS /ws/monitor` — Real-time simulation flow events, alert notifications, and progression updates.
