# SENTINEL AI — System Architecture

## Overview
SENTINEL AI separates data engineering, supervised machine learning, backend orchestration, SQLite persistence, and the React SOC interface into modular layers:

1. **Data & Preprocessing Layer (`ml_engine/preprocessing/`)**
   - `loader.py`: Safe ZIP extraction (Zip Slip & path-length/whitespace guards), CSV discovery, encoding fallback (`utf-8-sig`, `cp1252`, `latin-1`), dataset inspection, and schema compatibility checks.
   - `cleaner.py`: Drops blank/repeated header rows, removes exact duplicates, replaces `+inf`/`-inf` with `NaN`, separates endpoint/timestamp metadata from ML features (`Flow ID`, `Source IP`, `Destination IP`, `Timestamp` excluded from model input).
   - `feature_engineering.py`: Stateless within-flow ratios (`Fwd_Bwd_Packet_Ratio`, `Fwd_Bwd_Bytes_Ratio`, `Avg_Bytes_Per_Packet`, `Flow_Duration_Sec`).
   - `encoder.py`, `scaler.py`, `pipeline.py`: Training-only `SimpleImputer(median)` + `StandardScaler` + `FlowLabelEncoder` serialized with `joblib` for leakage-free test evaluation and inference.

2. **Supervised ML & Imbalance Benchmarking (`ml_engine/training/`)**
   - `imbalance.py`: Implements and compares `original`, `class_weight`, `random_oversample`, `smote`, and `random_undersample` exclusively on training splits.
   - `compare_models.py` & `evaluate.py`: Tunes hyperparameters on an internal validation split, evaluates Random Forest, XGBoost, Decision Tree, and Logistic Regression on held-out test data, and selects the champion model by **Macro F1**.

3. **Backend Services & Persistence (`backend/app/`)**
   - `services/classifier.py`: Cached model inference with calibrated confidence interpretation and low-confidence warnings.
   - `services/progression_engine.py`: Sliding-window endpoint correlation (`(src, dst)`, `src`, `dst`, service fallback) and configurable behavioral stage transitions (`NORMAL`, `SUSPICIOUS`, `POTENTIAL_PROGRESSION`, `HIGH_RISK_PROGRESSION`).
   - `services/threat_intelligence.py`: Evidence-based MITRE ATT&CK, CAPEC, and NVD API 2.0 integration with disk caching, rate limiting, and offline graceful fallback.
   - `services/traffic_replay.py`: Asynchronous chronological dataset replay (`SIMULATED_DATA_REPLAY`) over `/ws/monitor` WebSockets.
   - `services/alert_engine.py`: Cooldown-based alert deduplication and CSV-safe export.
   - `database/`: SQLAlchemy ORM (`NetworkFlow`, `Prediction`, `SecurityAlert`, `AttackEvent`, `ProgressionCase`, `ThreatIntelligenceRecord`, `ModelMetadataRecord`, `SimulationSession`).

4. **SOC Frontend (`frontend/src/`)**
   - React 18 + TypeScript + Tailwind CSS + Framer Motion + Recharts + Plotly + Three.js (`@react-three/fiber`) + Howler.js + TanStack Query.
