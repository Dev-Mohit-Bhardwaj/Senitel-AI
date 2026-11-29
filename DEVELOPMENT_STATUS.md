# SENTINEL AI — Development Status

**Current Phase:** Phase 10 — Final Delivery & Verification (Completed)
**Last Updated:** 2026-11-26

## Dataset Inventory (`./Datasets` & `./data`)
- `CICIDS2017.zip` (`TrafficLabelling/` — 8 CSVs extracted to `data/raw/cicids2017/`, 2,830,743 raw rows, 15 attack classes)
- `CICIDS2017 (2).zip` (`MachineLearningCVE/` — available in `Datasets/`)
- `CICIDS2018.zip` (available in `Datasets/` for cross-dataset compatibility checks)
- `UNSW-NB-15.zip` (available in `Datasets/` for separate evaluation)
- `CIC_IOT_DATASET_2023.zip` (available in `Datasets/` as optional IoT extension)
- `data/sample/cicids2017_authentic_replay.csv` (chronological authentic flow replay sample generated from CICIDS2017)

## Completed Modules
- [x] Phase 1: Project Foundation (venv, dependencies, React + Vite + Tailwind, FastAPI skeleton)
- [x] Phase 2: Dataset Acquisition & Preprocessing (`ml_engine/preprocessing/`, leakage-safe pipeline)
- [x] Phase 3: Machine Learning Engine (RF, XGBoost, Decision Tree, Logistic Regression + 5 imbalance strategies)
- [x] Phase 4: Attack Progression Engine (`backend/app/services/progression_engine.py`)
- [x] Phase 5: Threat Intelligence Integration (MITRE ATT&CK, CAPEC, NVD/CVE with caching & fallback)
- [x] Phase 6: Backend API & SQLite Database (`backend/app/api/`, `backend/app/database/`, WebSockets)
- [x] Phase 7: React SOC Frontend (10 pages, Three.js, Plotly, Recharts, Framer Motion, Howler.js)
- [x] Phase 8: End-to-End Integration (API, DB, classification, alerts, progression, replay)
- [x] Phase 9: Performance Optimization (code-split Vite chunks, batched WebGL edges, DB pagination, throttled query invalidations)
- [x] Phase 10: Final Documentation & Delivery (`README.md`, `docs/*.md`)

## Testing Status
- **Backend Pytest Suite:** `19/19` tests passed (`test_api_and_db.py`, `test_ml_pipeline.py`, `test_preprocessing.py`, `test_progression.py`, `test_threat_intelligence.py`)
- **Frontend Build (`tsc -b && vite build`):** Passed cleanly
- **Frontend Vitest Suite (`App.test.tsx`):** `4/4` tests passed

## Model Training Status
- **Trained Champion Model:** `XGBoost` (`v20261126-145356`) on `CICIDS2017`
- **Metrics (32,134 test flows):** Macro F1 = `0.9586`, Weighted F1 = `0.9984`, Accuracy = `0.9984`
- **Artifacts Saved:** `ml_engine/models/best_model.joblib`, `ml_engine/models/preprocessing_pipeline.joblib`, `ml_engine/models/model_metadata.json`, `ml_engine/reports/evaluation_report.json`

## Known Limitations / Notes
- Running `TestClient` / ASGI loop tests on Windows requires running outside the restricted network sandbox due to Windows loopback socketpair creation (`anyio`).
- Live NVD CVE queries require outbound internet access (graceful offline message + local caching are verified).
