"""Tests for imbalance handling, supervised ML training, and metric calculation."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ml_engine.preprocessing.cleaner import clean_raw_dataframe
from ml_engine.preprocessing.pipeline import PreprocessingPipeline
from ml_engine.training.compare_models import train_and_compare_models
from ml_engine.training.imbalance import apply_imbalance_strategy


def _make_imbalanced_dataset(n_benign: int = 120, n_ddos: int = 40, n_scan: int = 18) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    rows = []
    for label, count, center in [("BENIGN", n_benign, 0.0), ("DDoS", n_ddos, 4.0), ("PortScan", n_scan, -4.0)]:
        for _ in range(count):
            rows.append(
                {
                    "Destination Port": int(rng.choice([80, 443, 22])),
                    "Flow Duration": float(abs(rng.normal(1000 + center * 200, 100))),
                    "Total Fwd Packets": float(max(1, rng.normal(10 + center * 3, 1.5))),
                    "Total Backward Packets": float(max(1, rng.normal(5 - center * 0.5, 1.0))),
                    "Total Length of Fwd Packets": float(max(10, rng.normal(500 + center * 100, 40))),
                    "Total Length of Bwd Packets": float(max(10, rng.normal(300, 30))),
                    "Label": label,
                }
            )
    return pd.DataFrame(rows)


def test_imbalance_strategies_resample_only_training():
    df = _make_imbalanced_dataset()
    X, y, report = clean_raw_dataframe(df)
    pipe = PreprocessingPipeline()
    pipe.fit(X, y)
    X_arr = pipe.transform_features(X)
    y_arr = pipe.transform_labels(y)

    for strat in ("original", "class_weight", "random_oversample", "smote", "random_undersample"):
        X_res, y_res, sw, rep = apply_imbalance_strategy(
            X_arr, y_arr, strategy=strat, max_samples_per_class=80, min_samples_per_class=25
        )
        assert len(X_res) == len(y_res)
        assert rep["strategy"] == strat
        if strat == "class_weight":
            assert sw is not None


def test_train_and_compare_models_computes_real_metrics():
    from sklearn.model_selection import train_test_split

    df = _make_imbalanced_dataset()
    X, y, _ = clean_raw_dataframe(df)
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, stratify=y, random_state=42)

    pipe = PreprocessingPipeline()
    pipe.fit(X_tr, y_tr)
    X_train = pipe.transform_features(X_tr)
    y_train = pipe.transform_labels(y_tr)
    X_test = pipe.transform_features(X_te)
    y_test = pipe.transform_labels(y_te)

    best_model, best_eval, all_evals, imb = train_and_compare_models(
        X_train,
        y_train,
        X_test,
        y_test,
        class_names=pipe.label_encoder.classes_,
        feature_names=pipe.selected_feature_columns_,
        imbalance_strategy="smote",
    )
    assert len(all_evals) == 4
    assert 0.0 <= best_eval["metrics"]["macro_f1"] <= 1.0
    assert len(best_eval["confusion_matrix"]["counts"]) == len(pipe.label_encoder.classes_)
    assert best_model is not None
