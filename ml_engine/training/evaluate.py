"""Comprehensive multiclass evaluation metrics, confusion matrix, and Plotly report builders."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)


def evaluate_classifier(
    model: Any,
    X_test: np.ndarray,
    y_test: np.ndarray,
    class_names: List[str],
    feature_names: List[str],
    model_name: str,
    training_time_sec: float,
    imbalance_strategy: str = "unknown",
) -> Dict[str, Any]:
    """Compute real evaluation metrics, confusion matrix, latency, and feature importance."""
    t0 = time.perf_counter()
    y_pred = model.predict(X_test)
    inference_total_sec = time.perf_counter() - t0
    latency_ms_per_1k = (inference_total_sec / max(1, len(X_test))) * 1000.0 * 1000.0

    labels = list(range(len(class_names)))
    acc = float(accuracy_score(y_test, y_pred))
    macro_p = float(precision_score(y_test, y_pred, labels=labels, average="macro", zero_division=0))
    macro_r = float(recall_score(y_test, y_pred, labels=labels, average="macro", zero_division=0))
    macro_f1 = float(f1_score(y_test, y_pred, labels=labels, average="macro", zero_division=0))
    weighted_p = float(precision_score(y_test, y_pred, labels=labels, average="weighted", zero_division=0))
    weighted_r = float(recall_score(y_test, y_pred, labels=labels, average="weighted", zero_division=0))
    weighted_f1 = float(f1_score(y_test, y_pred, labels=labels, average="weighted", zero_division=0))

    cls_report = classification_report(
        y_test,
        y_pred,
        labels=labels,
        target_names=class_names,
        output_dict=True,
        zero_division=0,
    )

    per_class: List[Dict[str, Any]] = []
    for cname in class_names:
        entry = cls_report.get(cname, {})
        per_class.append(
            {
                "class_name": cname,
                "precision": round(float(entry.get("precision", 0.0)), 4),
                "recall": round(float(entry.get("recall", 0.0)), 4),
                "f1_score": round(float(entry.get("f1-score", 0.0)), 4),
                "support": int(entry.get("support", 0)),
            }
        )

    cm = confusion_matrix(y_test, y_pred, labels=labels)
    row_sums = cm.sum(axis=1, keepdims=True)
    cm_normalized = np.where(row_sums > 0, cm / np.maximum(row_sums, 1), 0.0)

    feature_importance = extract_feature_importance(model, feature_names, top_k=25)

    return {
        "model_name": model_name,
        "imbalance_strategy": imbalance_strategy,
        "test_samples": int(len(y_test)),
        "metrics": {
            "accuracy": round(acc, 4),
            "macro_precision": round(macro_p, 4),
            "macro_recall": round(macro_r, 4),
            "macro_f1": round(macro_f1, 4),
            "weighted_precision": round(weighted_p, 4),
            "weighted_recall": round(weighted_r, 4),
            "weighted_f1": round(weighted_f1, 4),
        },
        "training_time_sec": round(float(training_time_sec), 3),
        "inference_total_sec": round(float(inference_total_sec), 4),
        "inference_latency_ms_per_1k": round(float(latency_ms_per_1k), 3),
        "per_class_metrics": per_class,
        "confusion_matrix": {
            "labels": class_names,
            "counts": cm.tolist(),
            "normalized": np.round(cm_normalized, 4).tolist(),
        },
        "feature_importance": feature_importance,
    }


def extract_feature_importance(
    model: Any,
    feature_names: List[str],
    top_k: int = 25,
) -> List[Dict[str, Any]]:
    """Extract normalized feature importance from tree ensembles or linear baselines."""
    importances: Optional[np.ndarray] = None
    if hasattr(model, "feature_importances_"):
        importances = np.asarray(model.feature_importances_, dtype=np.float64)
    elif hasattr(model, "coef_"):
        coef = np.asarray(model.coef_, dtype=np.float64)
        importances = np.mean(np.abs(coef), axis=0) if coef.ndim > 1 else np.abs(coef)

    if importances is None or len(importances) != len(feature_names):
        return []

    total = float(np.sum(importances))
    if total > 0:
        importances = importances / total

    paired = sorted(
        zip(feature_names, importances.tolist()),
        key=lambda item: item[1],
        reverse=True,
    )[:top_k]

    return [
        {"feature": name, "importance": round(float(score), 5)}
        for name, score in paired
    ]


def save_evaluation_report(report: Dict[str, Any], output_path: Path) -> Path:
    """Persist evaluation results as downloadable JSON."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return output_path
