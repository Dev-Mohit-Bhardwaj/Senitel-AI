# SENTINEL AI
### Intelligent Network Threat Detection & Attack Progression Intelligence Platform

> *"Detect. Understand. Anticipate."*

SENTINEL AI is a full-stack academic cybersecurity monitoring platform combining supervised machine learning intrusion detection, temporal attack progression correlation, and public threat intelligence enrichment (MITRE ATT&CK, CAPEC, CVE/NVD) inside a Security Operations Center (SOC) web interface.

## Core Capabilities
1. **Authentic Dataset Acquisition & Inspection**: Validates, extracts, and inspects CICIDS2017 (`TrafficLabelling` and `MachineLearningCVE`), CICIDS2018, and UNSW-NB15 without synthetic data substitution.
2. **Leakage-Safe Preprocessing & Imbalance Handling**: Handles `inf`/`NaN`, exact duplicates, constant columns, timestamp/endpoint preservation for progression analysis, and compares Original, Class-Weighted, Random Oversampling, SMOTE, and Random Undersampling exclusively on training splits.
3. **Supervised Multiclass Classification**: Trains and evaluates Random Forest, XGBoost, Decision Tree, and Logistic Regression with Macro F1, Weighted F1, per-class F1, precision, recall, confusion matrix, and feature importance.
4. **Temporal Attack Progression Engine**: Sliding-window endpoint correlation and configurable transition rules (`NORMAL`, `SUSPICIOUS`, `POTENTIAL_PROGRESSION`, `HIGH_RISK_PROGRESSION`) with human-readable evidence.
5. **Threat Intelligence Integration**: Evidence-based mapping to MITRE ATT&CK, CAPEC, and NVD/CVE with caching, rate limiting, and offline graceful degradation.
6. **Real-Time Traffic Replay & Alert Center**: Chronological dataset replay over WebSockets (`SIMULATED DATA REPLAY`) with deduplicated alert management and CSV export.

## Quick Start (Windows Automated Setup)
- **First-time setup or activate `.venv` anytime:** Double-click `activate_venv.bat` (or run `call activate_venv.bat` in CMD / `.\activate_venv.ps1` in PowerShell). It automatically creates `.venv` if missing, installs `backend/requirements.txt`, enables `.githooks`, and activates the virtual environment.
- **Pull latest updates & activate `.venv`:** Run `pull_and_activate.bat` (or `git pull` with `.githooks/post-merge` enabled to sync dependencies automatically).
- **One-click launch (Backend + Frontend):** Double-click `start_sentinel.bat`.

## Manual Quick Start
1. Copy `.env.example` to `.env` if custom paths or an NVD API key are needed.
2. Backend setup:
   ```powershell
   python -m venv .venv --system-site-packages
   .\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
   .\.venv\Scripts\python.exe scripts\run_backend.py
   ```
3. Frontend setup:
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
4. Train models on authentic CICIDS2017 data:
   ```powershell
   .\.venv\Scripts\python.exe scripts\train_models.py
   ```
