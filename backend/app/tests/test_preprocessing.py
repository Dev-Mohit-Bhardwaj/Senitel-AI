"""Tests for dataset loading, cleaning, leakage prevention, and preprocessing pipeline."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ml_engine.preprocessing.cleaner import clean_raw_dataframe
from ml_engine.preprocessing.loader import build_feature_compatibility_report, normalize_column_name
from ml_engine.preprocessing.pipeline import PreprocessingPipeline
from ml_engine.preprocessing.validator import validate_dataframe_schema


def _make_sample_flow_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            " Flow ID": [f"F-{i}" for i in range(12)],
            " Source IP": ["192.168.10.5"] * 6 + ["172.16.0.1"] * 6,
            " Destination IP": ["192.168.10.50"] * 12,
            " Timestamp": [f"07/07/2017 13:0{i % 6}:00" for i in range(12)],
            " Destination Port": [80, 443, 80, 22, 80, 443, 80, 80, 22, 22, 80, 80],
            " Flow Duration": [1000, 2000, np.inf, 500, 1200, 1800, 90000, 85000, 400, 450, 88000, 91000],
            " Total Fwd Packets": [2, 4, 3, np.nan, 5, 6, 120, 110, 15, 16, 130, 125],
            " Total Backward Packets": [1, 2, 1, 1, 2, 3, 2, 1, 10, 11, 2, 1],
            " Total Length of Fwd Packets": [120, 240, 180, 60, 300, 360, 12000, 11000, 900, 950, 13000, 12500],
            " Total Length of Bwd Packets": [60, 120, 60, 60, 120, 180, 100, 80, 600, 650, 90, 80],
            " Constant Col": [0] * 12,
            " Label": ["BENIGN"] * 6 + ["DDoS"] * 3 + ["SSH-Patator"] * 3,
        }
    )


def test_clean_raw_dataframe_handles_inf_nan_and_excludes_ids():
    df = _make_sample_flow_df()
    # Add an exact duplicate row
    df = pd.concat([df, df.iloc[[0]]], ignore_index=True)

    X, y, report = clean_raw_dataframe(df, drop_duplicates=True, preserve_label=True)
    assert report["duplicates_removed"] == 1
    assert report["infinite_values_replaced_with_nan"] == 1
    assert "Flow ID" not in X.columns
    assert "Source IP" not in X.columns
    assert "Timestamp" not in X.columns
    assert "Label" not in X.columns
    assert len(X) == 12
    assert len(y) == 12


def test_pipeline_fit_transform_prevents_leakage_and_drops_constants():
    df = _make_sample_flow_df()
    X, y, report = clean_raw_dataframe(df)
    pipeline = PreprocessingPipeline(scaler_strategy="standard")
    pipeline.fit(X.iloc[:9], y.iloc[:9], categorical_columns=report["categorical_columns"])

    assert "Constant Col" in pipeline.constant_columns_dropped_
    X_test_scaled = pipeline.transform_features(X.iloc[9:])
    assert X_test_scaled.shape[0] == 3
    assert X_test_scaled.shape[1] == len(pipeline.selected_feature_columns_)
    assert np.isfinite(X_test_scaled).all()


def test_schema_validator_and_compatibility_report():
    df = _make_sample_flow_df()
    df.columns = [normalize_column_name(c) for c in df.columns]
    res = validate_dataframe_schema(df, require_label=True)
    assert res["valid"] is True
    assert res["label_column"] == "Label"

    compat = build_feature_compatibility_report(
        ["Destination Port", "Flow Duration", "Label"],
        ["Dst Port", "Flow Duration", "Label"],
        "CICIDS2017",
        "CICIDS2018",
    )
    assert compat["directly_compatible"] is False
