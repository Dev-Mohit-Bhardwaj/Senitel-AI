"""Dataset acquisition, inspection, validation, preprocessing, and training APIs."""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, Query, UploadFile

from backend.app.core.config import get_settings
from backend.app.database.repository import save_model_metadata_record
from backend.app.database.session import session_scope
from backend.app.services.classifier import ClassifierService
from ml_engine.preprocessing.loader import (
    DATASET_CATALOG,
    build_feature_compatibility_report,
    discover_csv_files,
    ensure_cicids2017_extracted,
    inspect_csv_dataset,
    read_csv_robust,
    safe_extract_zip,
)
from ml_engine.preprocessing.validator import validate_dataframe_schema
from ml_engine.training.train import run_training_pipeline

router = APIRouter(prefix="/api/datasets", tags=["Datasets"])

_TRAINING_JOB: Dict[str, Any] = {
    "status": "IDLE",
    "stage": "Not started",
    "progress": 0,
    "started_at": None,
    "completed_at": None,
    "error": None,
    "result_summary": None,
}


def _dataset_folder_status(key: str, raw_base: Path, source_zip_dir: Path) -> Dict[str, Any]:
    meta = DATASET_CATALOG[key]
    raw_dir = raw_base / key
    csvs = discover_csv_files(raw_dir)
    zips_found = [z for z in meta.get("zip_candidates", []) if (source_zip_dir / z).exists()]
    return {
        "id": key,
        "name": meta["name"],
        "role": meta["role"],
        "official_url": meta["official_url"],
        "expected_files": meta["expected_files"],
        "notes": meta["notes"],
        "manual_instructions": meta["manual_instructions"],
        "extracted_csv_count": len(csvs),
        "extracted_csv_files": [p.name for p in csvs],
        "local_zip_archives_found": zips_found,
        "status": "EXTRACTED_READY" if csvs else ("ARCHIVE_AVAILABLE" if zips_found else "NOT_PRESENT"),
    }


@router.get("")
async def list_datasets() -> Dict[str, Any]:
    settings = get_settings()
    raw_base = settings.DATA_DIR / "raw"
    catalog = [_dataset_folder_status(k, raw_base, settings.RAW_DATASETS_SOURCE_DIR) for k in DATASET_CATALOG]

    replay_files = []
    for folder in (settings.DATA_DIR / "sample", settings.DATA_DIR / "raw" / "cicids2017"):
        for p in discover_csv_files(folder)[:12]:
            replay_files.append(
                {
                    "name": p.name,
                    "path": str(p),
                    "size_mb": round(p.stat().st_size / (1024 * 1024), 2),
                }
            )

    prep_report_path = settings.REPORTS_DIR / "preprocessing_report.json"
    prep_report = None
    if prep_report_path.exists():
        try:
            prep_report = json.loads(prep_report_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            prep_report = None

    return {
        "datasets": catalog,
        "replay_files": replay_files,
        "preprocessing_report": prep_report,
        "training_job": _TRAINING_JOB,
    }


@router.post("/extract")
async def extract_local_dataset(dataset_id: str = Query(default="cicids2017")) -> Dict[str, Any]:
    if dataset_id not in DATASET_CATALOG:
        raise HTTPException(status_code=404, detail=f"Unknown dataset_id: {dataset_id}")
    settings = get_settings()
    raw_dir = settings.DATA_DIR / "raw" / dataset_id
    if dataset_id == "cicids2017":
        res = await asyncio.to_thread(
            ensure_cicids2017_extracted,
            raw_dir,
            settings.RAW_DATASETS_SOURCE_DIR,
            True,
        )
        return res

    zips = DATASET_CATALOG[dataset_id].get("zip_candidates", [])
    for zname in zips:
        zpath = settings.RAW_DATASETS_SOURCE_DIR / zname
        if zpath.exists():
            extracted = await asyncio.to_thread(safe_extract_zip, zpath, raw_dir)
            return {
                "status": "ready",
                "source": str(zpath),
                "csv_files": [str(p) for p in extracted if p.suffix.lower() == ".csv"],
                "extracted_now": True,
            }
    raise HTTPException(
        status_code=404,
        detail=f"No local archive found for {dataset_id}. {DATASET_CATALOG[dataset_id]['manual_instructions']}",
    )


@router.get("/inspect")
async def inspect_dataset(
    dataset_id: str = Query(default="cicids2017"),
    sample_rows: Optional[int] = Query(default=25000, ge=500, le=500000),
) -> Dict[str, Any]:
    settings = get_settings()
    raw_dir = settings.DATA_DIR / "raw" / dataset_id
    csvs = discover_csv_files(raw_dir)
    if dataset_id == "cicids2017" and not csvs:
        acq = await asyncio.to_thread(
            ensure_cicids2017_extracted, raw_dir, settings.RAW_DATASETS_SOURCE_DIR, True
        )
        csvs = acq.get("csv_files", [])
    if not csvs:
        raise HTTPException(
            status_code=404,
            detail=f"No CSV files extracted for {dataset_id}. Extract or upload authentic dataset files first.",
        )

    # Prefer TrafficLabelling folder if present for CICIDS2017
    tl = [p for p in csvs if "trafficlabelling" in str(p).lower()]
    target_csvs = tl if tl else csvs
    inspection = await asyncio.to_thread(inspect_csv_dataset, target_csvs, sample_rows)
    inspection["dataset_id"] = dataset_id
    inspection["sampled_rows_per_file"] = sample_rows
    return inspection


@router.get("/compatibility")
async def dataset_compatibility(
    source_id: str = Query(default="cicids2017"),
    target_id: str = Query(default="cicids2018"),
) -> Dict[str, Any]:
    settings = get_settings()
    src_csvs = discover_csv_files(settings.DATA_DIR / "raw" / source_id)
    tgt_csvs = discover_csv_files(settings.DATA_DIR / "raw" / target_id)
    if not src_csvs or not tgt_csvs:
        raise HTTPException(
            status_code=404,
            detail="Both source and target datasets must be extracted first to run schema compatibility analysis.",
        )
    src_df = await asyncio.to_thread(read_csv_robust, src_csvs[0], 5)
    tgt_df = await asyncio.to_thread(read_csv_robust, tgt_csvs[0], 5)
    return build_feature_compatibility_report(
        list(src_df.columns), list(tgt_df.columns), source_id.upper(), target_id.upper()
    )


@router.post("/upload")
async def upload_dataset(file: UploadFile = File(...)) -> Dict[str, Any]:
    settings = get_settings()
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")
    suffix = Path(file.filename).suffix.lower()
    if suffix not in (".csv", ".zip"):
        raise HTTPException(status_code=400, detail="Only .csv and .zip dataset files are permitted.")

    safe_name = Path(file.filename).name.replace("..", "")
    upload_dir = settings.DATA_DIR / "raw" / "uploaded"
    upload_dir.mkdir(parents=True, exist_ok=True)
    dest = upload_dir / f"{uuid.uuid4().hex[:6]}_{safe_name}"

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    written = 0
    with open(dest, "wb") as out:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            written += len(chunk)
            if written > max_bytes:
                out.close()
                dest.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=413,
                    detail=f"Uploaded file exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit.",
                )
            out.write(chunk)

    extracted_csvs = []
    if suffix == ".zip":
        extracted_dir = upload_dir / dest.stem
        extracted_csvs = [
            p for p in await asyncio.to_thread(safe_extract_zip, dest, extracted_dir) if p.suffix.lower() == ".csv"
        ]
    else:
        extracted_csvs = [dest]

    if not extracted_csvs:
        raise HTTPException(status_code=400, detail="Uploaded archive contained no valid CSV files.")

    inspection = await asyncio.to_thread(inspect_csv_dataset, extracted_csvs, 20000)
    return {
        "status": "uploaded",
        "filename": safe_name,
        "saved_paths": [str(p) for p in extracted_csvs],
        "inspection": inspection,
    }


@router.post("/validate")
async def validate_dataset(file: UploadFile = File(...)) -> Dict[str, Any]:
    if not file.filename or Path(file.filename).suffix.lower() != ".csv":
        raise HTTPException(status_code=400, detail="Please upload a .csv file for schema validation.")
    settings = get_settings()
    tmp_path = settings.DATA_DIR / "processed" / f"_validate_{uuid.uuid4().hex[:8]}.csv"
    try:
        content = await file.read()
        if len(content) > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
            raise HTTPException(status_code=413, detail="File exceeds maximum upload size.")
        tmp_path.write_bytes(content)
        df = await asyncio.to_thread(read_csv_robust, tmp_path, 5000)
        classifier = ClassifierService.get_instance()
        req_features = classifier.get_expected_raw_features() if classifier.is_ready else None
        return validate_dataframe_schema(df, required_features=req_features, require_label=False)
    finally:
        tmp_path.unlink(missing_ok=True)


def _run_training_background(sample_total: int, imbalance_strategy: str) -> None:
    global _TRAINING_JOB
    settings = get_settings()
    try:
        _TRAINING_JOB.update(
            {
                "status": "RUNNING",
                "stage": "Extracting, preprocessing & training supervised models on CICIDS2017...",
                "progress": 25,
                "error": None,
            }
        )
        metadata = run_training_pipeline(
            raw_dir=settings.DATA_DIR / "raw" / "cicids2017",
            source_zip_dir=settings.RAW_DATASETS_SOURCE_DIR,
            processed_dir=settings.DATA_DIR / "processed",
            sample_dir=settings.DATA_DIR / "sample",
            models_dir=settings.MODEL_ARTIFACTS_DIR,
            reports_dir=settings.REPORTS_DIR,
            stratified_sample_total=sample_total,
            imbalance_strategy=imbalance_strategy,
        )
        with session_scope() as db:
            save_model_metadata_record(db, metadata)
        ClassifierService.get_instance().reload()
        _TRAINING_JOB.update(
            {
                "status": "COMPLETED",
                "stage": f"Selected {metadata['selected_model_name']} (Macro F1: {metadata['best_model_evaluation']['metrics']['macro_f1']})",
                "progress": 100,
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "result_summary": {
                    "selected_model_name": metadata["selected_model_name"],
                    "metrics": metadata["best_model_evaluation"]["metrics"],
                    "model_version": metadata["model_version"],
                },
            }
        )
    except Exception as exc:
        _TRAINING_JOB.update(
            {
                "status": "FAILED",
                "stage": "Training failed",
                "progress": 0,
                "error": str(exc),
                "completed_at": datetime.now(timezone.utc).isoformat(),
            }
        )


@router.post("/train")
async def trigger_training(
    background_tasks: BackgroundTasks,
    sample_total: int = Query(default=160000, ge=10000, le=500000),
    imbalance_strategy: str = Query(default="smote"),
) -> Dict[str, Any]:
    if _TRAINING_JOB["status"] == "RUNNING":
        return {"message": "Training job already running.", "job": _TRAINING_JOB}

    _TRAINING_JOB.update(
        {
            "status": "RUNNING",
            "stage": "Queued training pipeline...",
            "progress": 5,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "completed_at": None,
            "error": None,
        }
    )
    background_tasks.add_task(_run_training_background, sample_total, imbalance_strategy)
    return {"message": "Supervised ML training started in background.", "job": _TRAINING_JOB}


@router.get("/training-status")
async def get_training_status() -> Dict[str, Any]:
    return _TRAINING_JOB
