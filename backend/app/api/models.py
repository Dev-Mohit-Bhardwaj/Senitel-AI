"""ML model evaluation, comparison, and report download endpoints."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from backend.app.core.config import get_settings
from backend.app.services.classifier import ClassifierService

router = APIRouter(prefix="/api/model", tags=["Model Evaluation"])


@router.get("/performance")
async def get_model_performance() -> Dict[str, Any]:
    classifier = ClassifierService.get_instance()
    if not classifier.is_ready:
        return {
            "model_loaded": False,
            "message": "No trained model artifacts found yet. Train models via Dataset Laboratory or scripts/train_models.py.",
        }
    meta = classifier.get_metadata()
    return {
        "model_loaded": True,
        "model_version": meta.get("model_version"),
        "trained_at_utc": meta.get("trained_at_utc"),
        "dataset_name": meta.get("dataset_name"),
        "dataset_source_url": meta.get("dataset_source_url"),
        "selected_model_name": meta.get("selected_model_name"),
        "selection_criterion": meta.get("selection_criterion", "macro_f1"),
        "imbalance_strategy": meta.get("imbalance_strategy"),
        "classes": meta.get("classes", []),
        "selected_features_count": len(meta.get("selected_features", [])),
        "raw_dataset_inspection": meta.get("raw_dataset_inspection", {}),
        "best_model_evaluation": meta.get("best_model_evaluation", {}),
        "imbalance_analysis": meta.get("imbalance_analysis", {}),
    }


@router.get("/comparison")
async def get_model_comparison() -> Dict[str, Any]:
    classifier = ClassifierService.get_instance()
    if not classifier.is_ready:
        return {"model_loaded": False, "models": [], "imbalance_comparison": []}
    meta = classifier.get_metadata()
    return {
        "model_loaded": True,
        "selected_model_name": meta.get("selected_model_name"),
        "selection_criterion": meta.get("selection_criterion", "macro_f1"),
        "models": meta.get("model_comparison", []),
        "imbalance_comparison": meta.get("imbalance_analysis", {}).get("strategy_benchmark", {}),
    }


@router.get("/report/download")
async def download_evaluation_report():
    settings = get_settings()
    report_path = settings.REPORTS_DIR / "evaluation_report.json"
    if not report_path.exists():
        raise HTTPException(status_code=404, detail="Evaluation report not generated yet.")
    return FileResponse(
        path=str(report_path),
        media_type="application/json",
        filename="sentinel_ai_model_evaluation_report.json",
    )
