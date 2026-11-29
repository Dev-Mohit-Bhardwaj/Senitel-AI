"""End-to-end leakage-free preprocessing pipeline for training and inference."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer

from ml_engine.preprocessing.cleaner import clean_raw_dataframe
from ml_engine.preprocessing.encoder import CategoricalFeatureEncoder, FlowLabelEncoder
from ml_engine.preprocessing.feature_engineering import engineer_flow_features
from ml_engine.preprocessing.loader import normalize_column_name
from ml_engine.preprocessing.scaler import FeatureScaler


class PreprocessingPipeline:
    """
    Reproducible preprocessing pipeline fit exclusively on training data
    and serialized for consistent test evaluation and real-time inference.
    """

    def __init__(self, scaler_strategy: str = "standard") -> None:
        self.scaler_strategy = scaler_strategy
        self.cat_encoder = CategoricalFeatureEncoder()
        self.label_encoder = FlowLabelEncoder()
        self.imputer = SimpleImputer(strategy="median")
        self.scaler = FeatureScaler(strategy=scaler_strategy)

        self.raw_feature_columns_: List[str] = []
        self.selected_feature_columns_: List[str] = []
        self.constant_columns_dropped_: List[str] = []
        self.categorical_columns_: List[str] = []
        self.fit_timestamp_: Optional[str] = None
        self.dataset_name_: Optional[str] = None
        self.is_fitted_: bool = False

    def fit(
        self,
        X_train_raw: pd.DataFrame,
        y_train_raw: pd.Series,
        categorical_columns: Optional[List[str]] = None,
        dataset_name: str = "CICIDS2017",
    ) -> "PreprocessingPipeline":
        """Fit imputer, constant-column filter, encoders, and scaler on training split only."""
        self.dataset_name_ = dataset_name
        self.raw_feature_columns_ = list(X_train_raw.columns)
        self.categorical_columns_ = list(categorical_columns or [])

        X_eng = engineer_flow_features(X_train_raw)
        self.cat_encoder.fit(X_eng, self.categorical_columns_)
        X_enc = self.cat_encoder.transform(X_eng)

        # Ensure all columns are numeric float64
        for col in X_enc.columns:
            X_enc[col] = pd.to_numeric(X_enc[col], errors="coerce")

        # Identify constant / zero-variance columns strictly on training set
        nunique = X_enc.nunique(dropna=True)
        self.constant_columns_dropped_ = [str(c) for c in nunique[nunique <= 1].index.tolist()]
        self.selected_feature_columns_ = [
            str(c) for c in X_enc.columns if str(c) not in self.constant_columns_dropped_
        ]

        X_sel = X_enc[self.selected_feature_columns_].copy()
        arr_imputed = self.imputer.fit_transform(X_sel.to_numpy(dtype=np.float64))
        X_imp_df = pd.DataFrame(arr_imputed, columns=self.selected_feature_columns_, index=X_sel.index)

        self.scaler.fit(X_imp_df)
        self.label_encoder.fit(y_train_raw)

        self.fit_timestamp_ = datetime.now(timezone.utc).isoformat()
        self.is_fitted_ = True
        return self

    def transform_features(self, X_raw: pd.DataFrame) -> np.ndarray:
        """Apply fitted transformations to raw feature DataFrame (val, test, or live inference)."""
        if not self.is_fitted_:
            raise RuntimeError("PreprocessingPipeline must be fit before calling transform_features.")

        work = X_raw.copy()
        work.columns = [normalize_column_name(str(c)) for c in work.columns]

        # Align raw columns so inference works even if extra metadata cols are present or minor cols omitted
        aligned = pd.DataFrame(index=work.index)
        for col in self.raw_feature_columns_:
            if col in work.columns:
                aligned[col] = work[col]
            else:
                aligned[col] = np.nan

        X_eng = engineer_flow_features(aligned)
        X_enc = self.cat_encoder.transform(X_eng)

        for col in self.selected_feature_columns_:
            if col not in X_enc.columns:
                X_enc[col] = np.nan
            X_enc[col] = pd.to_numeric(X_enc[col], errors="coerce")

        X_sel = X_enc[self.selected_feature_columns_]
        arr_imputed = self.imputer.transform(X_sel.to_numpy(dtype=np.float64))
        X_imp_df = pd.DataFrame(arr_imputed, columns=self.selected_feature_columns_, index=X_sel.index)
        return self.scaler.transform(X_imp_df)

    def transform_labels(self, y_raw: pd.Series) -> np.ndarray:
        if not self.is_fitted_:
            raise RuntimeError("PreprocessingPipeline must be fit before calling transform_labels.")
        return self.label_encoder.transform(y_raw)

    def transform_single_record(self, record: Dict[str, Any]) -> np.ndarray:
        """Transform a single JSON network-flow dict into a model-ready 2D numpy array."""
        df = pd.DataFrame([record])
        return self.transform_features(df)

    def get_schema_summary(self) -> Dict[str, Any]:
        return {
            "dataset_name": self.dataset_name_,
            "fit_timestamp_utc": self.fit_timestamp_,
            "scaler_strategy": self.scaler_strategy,
            "raw_feature_count": len(self.raw_feature_columns_),
            "selected_feature_count": len(self.selected_feature_columns_),
            "constant_columns_dropped": self.constant_columns_dropped_,
            "selected_features": self.selected_feature_columns_,
            "raw_features": self.raw_feature_columns_,
            "classes": self.label_encoder.classes_,
            "label_mapping": self.label_encoder.get_mapping(),
        }

    def save(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, path)
        return path

    @classmethod
    def load(cls, path: Path) -> "PreprocessingPipeline":
        obj = joblib.load(path)
        if not isinstance(obj, cls):
            raise TypeError(f"Expected PreprocessingPipeline in {path}, got {type(obj)}")
        return obj


def generate_preprocessing_report(
    clean_report: Dict[str, Any],
    pipeline: PreprocessingPipeline,
    y_train: pd.Series,
    y_test: pd.Series,
    output_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Build and optionally persist a complete JSON preprocessing report."""
    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "cleaning": clean_report,
        "schema": pipeline.get_schema_summary(),
        "split_summary": {
            "train_rows": int(len(y_train)),
            "test_rows": int(len(y_test)),
            "train_class_distribution": {str(k): int(v) for k, v in y_train.value_counts().items()},
            "test_class_distribution": {str(k): int(v) for k, v in y_test.value_counts().items()},
        },
    }
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
