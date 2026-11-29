"""Cached supervised ML inference service for single and batch network flow classification."""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd

from backend.app.core.config import get_settings
from backend.app.core.logging import get_logger
from ml_engine.preprocessing.loader import normalize_column_name
from ml_engine.preprocessing.pipeline import PreprocessingPipeline

logger = get_logger("classifier")


def interpret_confidence(prediction: str, confidence: float) -> tuple[str, Optional[str]]:
    """
    Provide calibrated interpretation of model output probability.
    Never describe classifier probability as guaranteed ground-truth attack certainty.
    """
    if confidence >= 0.85:
        return (
            "High relative model likelihood score; still requires analyst/contextual correlation.",
            None,
        )
    if confidence >= 0.60:
        return (
            "Moderate relative model likelihood score; inspect supporting flow features and adjacent events.",
            None if prediction.upper() == "BENIGN" else "Moderate confidence: corroborate with temporal/endpoint context.",
        )
    return (
        "Low relative model likelihood score; model output is uncertain.",
        "LOW CONFIDENCE WARNING: Classifier probability is below 60%. Do not treat as a confirmed threat without inspection.",
    )


def compute_severity(prediction: str, confidence: float) -> str:
    norm = prediction.strip().upper()
    if norm in ("BENIGN", "NORMAL"):
        return "INFO"
    if confidence < 0.55:
        return "LOW"
    if any(k in norm for k in ("HEARTBLEED", "INFILTRATION", "SQL INJECTION", "DDOS", "BOT")):
        return "CRITICAL" if confidence >= 0.80 else "HIGH"
    if any(k in norm for k in ("DOS", "PATATOR", "BRUTE", "XSS", "EXPLOIT")):
        return "HIGH" if confidence >= 0.72 else "MEDIUM"
    if "SCAN" in norm or "RECON" in norm:
        return "MEDIUM" if confidence >= 0.68 else "LOW"
    return "MEDIUM"


class ClassifierService:
    """Thread-safe singleton managing trained model and preprocessing pipeline artifacts."""

    _instance: Optional["ClassifierService"] = None
    _lock = threading.Lock()

    def __init__(self) -> None:
        self._model: Any = None
        self._pipeline: Optional[PreprocessingPipeline] = None
        self._metadata: Dict[str, Any] = {}
        self._artifact_lock = threading.RLock()
        self.reload()

    @classmethod
    def get_instance(cls) -> "ClassifierService":
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    def reload(self) -> bool:
        settings = get_settings()
        model_path = settings.MODEL_ARTIFACTS_DIR / "best_model.joblib"
        pipe_path = settings.MODEL_ARTIFACTS_DIR / "preprocessing_pipeline.joblib"
        meta_path = settings.MODEL_ARTIFACTS_DIR / "model_metadata.json"

        with self._artifact_lock:
            if not (model_path.exists() and pipe_path.exists()):
                self._model = None
                self._pipeline = None
                self._metadata = {}
                logger.warning("Trained ML artifacts not yet present in %s", settings.MODEL_ARTIFACTS_DIR)
                return False

            self._model = joblib.load(model_path)
            self._pipeline = PreprocessingPipeline.load(pipe_path)
            if meta_path.exists():
                try:
                    self._metadata = json.loads(meta_path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    self._metadata = {}
            logger.info(
                "Loaded ML model '%s' (%s) with %d features and %d classes",
                self._metadata.get("selected_model_name", "unknown"),
                self._metadata.get("model_version", "unknown"),
                len(self._pipeline.selected_feature_columns_),
                len(self._pipeline.label_encoder.classes_),
            )
            return True

    @property
    def is_ready(self) -> bool:
        return self._model is not None and self._pipeline is not None

    def get_metadata(self) -> Dict[str, Any]:
        with self._artifact_lock:
            return dict(self._metadata)

    def get_expected_raw_features(self) -> List[str]:
        with self._artifact_lock:
            if not self._pipeline:
                return []
            return list(self._pipeline.raw_feature_columns_)

    def predict_single(
        self,
        features: Dict[str, Any],
        flow_id: Optional[str] = None,
        timestamp: Optional[str] = None,
    ) -> Dict[str, Any]:
        with self._artifact_lock:
            if not self.is_ready:
                raise RuntimeError(
                    "No trained ML model is loaded. Train a model via Dataset Laboratory or scripts/train_models.py first."
                )
            assert self._pipeline is not None
            norm_features = {normalize_column_name(str(k)): v for k, v in features.items()}
            X_vec = self._pipeline.transform_single_record(norm_features)
            return self._score_matrix(
                X_vec,
                raw_rows=[norm_features],
                flow_ids=[flow_id or f"FLOW-{uuid.uuid4().hex[:8].upper()}"],
                timestamps=[timestamp],
            )[0]

    def predict_batch_dataframe(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        with self._artifact_lock:
            if not self.is_ready:
                raise RuntimeError(
                    "No trained ML model is loaded. Train a model via Dataset Laboratory or scripts/train_models.py first."
                )
            assert self._pipeline is not None
            work = df.copy()
            work.columns = [normalize_column_name(str(c)) for c in work.columns]
            X_mat = self._pipeline.transform_features(work)

            flow_ids = (
                work["Flow ID"].astype(str).tolist()
                if "Flow ID" in work.columns
                else [f"FLOW-{i + 1:05d}" for i in range(len(work))]
            )
            timestamps = (
                work["Timestamp"].astype(str).tolist()
                if "Timestamp" in work.columns
                else [None] * len(work)
            )
            raw_rows = work.to_dict(orient="records")
            return self._score_matrix(X_mat, raw_rows=raw_rows, flow_ids=flow_ids, timestamps=timestamps)

    def _score_matrix(
        self,
        X_mat: np.ndarray,
        raw_rows: List[Dict[str, Any]],
        flow_ids: List[str],
        timestamps: List[Optional[str]],
    ) -> List[Dict[str, Any]]:
        assert self._pipeline is not None
        classes = self._pipeline.label_encoder.classes_
        model_version = self._metadata.get("model_version", "v1")

        if hasattr(self._model, "predict_proba"):
            probs_matrix = self._model.predict_proba(X_mat)
            pred_indices = np.argmax(probs_matrix, axis=1)
        else:
            pred_indices = self._model.predict(X_mat)
            probs_matrix = None

        results: List[Dict[str, Any]] = []
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")

        for i, pred_idx in enumerate(pred_indices):
            idx_int = int(pred_idx)
            label = classes[idx_int] if 0 <= idx_int < len(classes) else str(idx_int)

            class_probs: Dict[str, float] = {}
            if probs_matrix is not None:
                row_probs = probs_matrix[i]
                confidence = float(row_probs[idx_int])
                top_pairs = sorted(
                    zip(classes, row_probs.tolist()),
                    key=lambda kv: kv[1],
                    reverse=True,
                )[:5]
                class_probs = {str(k): round(float(v), 4) for k, v in top_pairs}
            else:
                confidence = 1.0

            interp, warning = interpret_confidence(label, confidence)
            severity = compute_severity(label, confidence)
            status = "BENIGN" if label.strip().upper() in ("BENIGN", "NORMAL") else "MALICIOUS"

            raw = raw_rows[i]
            highlights = {
                k: raw.get(k)
                for k in (
                    "Destination Port",
                    "Flow Duration",
                    "Total Fwd Packets",
                    "Total Backward Packets",
                    "Flow Packets/s",
                    "Flow Bytes/s",
                )
                if k in raw
            }

            results.append(
                {
                    "flow_id": flow_ids[i],
                    "prediction": label,
                    "confidence": round(confidence, 4),
                    "confidence_interpretation": interp,
                    "confidence_warning": warning,
                    "severity": severity,
                    "status": status,
                    "timestamp": timestamps[i] or now_iso,
                    "model_version": model_version,
                    "class_probabilities": class_probs,
                    "feature_highlights": highlights,
                }
            )
        return results
