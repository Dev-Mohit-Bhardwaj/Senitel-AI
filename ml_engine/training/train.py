"""Reproducible end-to-end training orchestrator for SENTINEL AI."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from ml_engine.preprocessing.cleaner import clean_raw_dataframe
from ml_engine.preprocessing.encoder import normalize_attack_label
from ml_engine.preprocessing.loader import (
    ensure_cicids2017_extracted,
    inspect_csv_dataset,
    load_dataset_dataframe,
)
from ml_engine.preprocessing.pipeline import PreprocessingPipeline, generate_preprocessing_report
from ml_engine.preprocessing.validator import extract_event_metadata
from ml_engine.training.compare_models import train_and_compare_models
from ml_engine.training.evaluate import save_evaluation_report


def run_training_pipeline(
    raw_dir: Path,
    source_zip_dir: Path,
    processed_dir: Path,
    sample_dir: Path,
    models_dir: Path,
    reports_dir: Path,
    dataset_name: str = "CICIDS2017",
    stratified_sample_total: int = 180_000,
    test_size: float = 0.2,
    imbalance_strategy: str = "smote",
    min_class_samples: int = 10,
    random_state: int = 42,
) -> Dict[str, Any]:
    """
    Execute the complete authentic-data ML pipeline:
    1. Locate/extract CICIDS2017 CSV files
    2. Inspect raw dataset
    3. Load & clean rows while preserving endpoint/timestamp metadata
    4. Stratified train-test split BEFORE fitting preprocessors or resampling
    5. Fit PreprocessingPipeline on X_train only
    6. Train & compare Random Forest, XGBoost, Decision Tree, Logistic Regression
    7. Select best model by Macro F1 and serialize artifacts + metadata
    """
    acq = ensure_cicids2017_extracted(raw_dir, source_zip_dir, prefer_traffic_labelling=True)
    if acq["status"] != "ready":
        raise FileNotFoundError(
            f"Authentic {dataset_name} CSV files not found. {acq.get('instructions', '')}"
        )

    csv_files: List[Path] = acq["csv_files"]
    raw_inspection = inspect_csv_dataset(csv_files)

    df_raw = load_dataset_dataframe(
        csv_files,
        stratified_sample_total=stratified_sample_total,
        random_state=random_state,
    )

    # Preserve authentic chronological replay sample (with real timestamps & endpoints)
    meta_all = extract_event_metadata(df_raw)
    X_raw, y_raw, clean_report = clean_raw_dataframe(df_raw, drop_duplicates=True, preserve_label=True)
    if y_raw is None:
        raise ValueError("Target label column not found after cleaning.")

    # Align metadata with post-deduplication rows
    # Recompute normalized labels and drop ultra-tiny classes only if < min_class_samples
    y_norm = y_raw.map(normalize_attack_label)
    class_counts = y_norm.value_counts()
    valid_classes = class_counts[class_counts >= min_class_samples].index.tolist()
    dropped_classes = {str(k): int(v) for k, v in class_counts[class_counts < min_class_samples].items()}

    keep_mask = y_norm.isin(valid_classes)
    X_filtered = X_raw.loc[keep_mask].reset_index(drop=True)
    y_filtered = y_norm.loc[keep_mask].reset_index(drop=True)

    # Save an authentic chronological replay slice (preserving real labels for evaluation/display & real timestamps)
    df_replay_source = df_raw.loc[X_raw.index[keep_mask]].copy()
    if "Timestamp" in df_replay_source.columns:
        df_replay_source["_parsed_ts"] = pd.to_datetime(
            df_replay_source["Timestamp"], dayfirst=True, errors="coerce"
        )
        df_replay_source = df_replay_source.sort_values("_parsed_ts", kind="mergesort").drop(columns=["_parsed_ts"])

    # Stratified sample across attack types sorted chronologically for realistic replay (~2,500 authentic flows)
    replay_sample = _build_chronological_replay_sample(df_replay_source, max_rows=2500, random_state=random_state)
    sample_dir.mkdir(parents=True, exist_ok=True)
    replay_path = sample_dir / "cicids2017_authentic_replay.csv"
    replay_sample.to_csv(replay_path, index=False)

    # Stratified Train-Test split BEFORE fitting pipeline or resampling
    X_train_df, X_test_df, y_train_s, y_test_s = train_test_split(
        X_filtered,
        y_filtered,
        test_size=test_size,
        stratify=y_filtered,
        random_state=random_state,
    )

    pipeline = PreprocessingPipeline(scaler_strategy="standard")
    pipeline.fit(
        X_train_df,
        y_train_s,
        categorical_columns=clean_report.get("categorical_columns", []),
        dataset_name=dataset_name,
    )

    X_train = pipeline.transform_features(X_train_df)
    X_test = pipeline.transform_features(X_test_df)
    y_train = pipeline.transform_labels(y_train_s)
    y_test = pipeline.transform_labels(y_test_s)

    # Save processed dataset summary & arrays
    processed_dir.mkdir(parents=True, exist_ok=True)
    preprocessing_report_path = reports_dir / "preprocessing_report.json"
    preprocessing_report = generate_preprocessing_report(
        clean_report,
        pipeline,
        y_train_s,
        y_test_s,
        output_path=preprocessing_report_path,
    )
    preprocessing_report["dropped_ultra_rare_classes"] = dropped_classes

    best_model, best_eval, all_evaluations, imbalance_summary = train_and_compare_models(
        X_train=X_train,
        y_train=y_train,
        X_test=X_test,
        y_test=y_test,
        class_names=pipeline.label_encoder.classes_,
        feature_names=pipeline.selected_feature_columns_,
        imbalance_strategy=imbalance_strategy,
        random_state=random_state,
    )

    models_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    best_model_path = models_dir / "best_model.joblib"
    pipeline_path = models_dir / "preprocessing_pipeline.joblib"
    metadata_path = models_dir / "model_metadata.json"
    eval_report_path = reports_dir / "evaluation_report.json"

    joblib.dump(best_model, best_model_path)
    pipeline.save(pipeline_path)

    model_version = datetime.now(timezone.utc).strftime("v%Y%m%d-%H%M%S")
    metadata = {
        "model_version": model_version,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_name": dataset_name,
        "dataset_source_url": "https://www.unb.ca/cic/datasets/ids-2017.html",
        "selected_model_name": best_eval["model_name"],
        "selection_criterion": "macro_f1",
        "imbalance_strategy": imbalance_summary["selected_strategy"],
        "classes": pipeline.label_encoder.classes_,
        "raw_features": pipeline.raw_feature_columns_,
        "selected_features": pipeline.selected_feature_columns_,
        "train_samples_before_resampling": int(len(y_train)),
        "test_samples": int(len(y_test)),
        "raw_dataset_inspection": {
            "file_count": raw_inspection["file_count"],
            "total_rows": raw_inspection["total_rows"],
            "total_size_mb": raw_inspection["total_size_mb"],
            "missing_values": raw_inspection["missing_values"],
            "infinite_values": raw_inspection["infinite_values"],
            "duplicate_rows": raw_inspection["duplicate_rows"],
            "class_distribution": raw_inspection["class_distribution"],
        },
        "dropped_ultra_rare_classes": dropped_classes,
        "best_model_evaluation": best_eval,
        "model_comparison": all_evaluations,
        "imbalance_analysis": imbalance_summary,
        "artifacts": {
            "best_model": str(best_model_path),
            "preprocessing_pipeline": str(pipeline_path),
            "evaluation_report": str(eval_report_path),
            "preprocessing_report": str(preprocessing_report_path),
            "authentic_replay_sample": str(replay_path),
        },
    }

    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    save_evaluation_report(metadata, eval_report_path)
    return metadata


def _build_chronological_replay_sample(
    df_sorted: pd.DataFrame,
    max_rows: int = 2500,
    random_state: int = 42,
) -> pd.DataFrame:
    """Select an authentic multi-class slice preserving chronological order for simulation replay."""
    if len(df_sorted) <= max_rows:
        return df_sorted.reset_index(drop=True)

    label_col = next((c for c in df_sorted.columns if c.lower() == "label"), None)
    if not label_col:
        return df_sorted.iloc[:max_rows].reset_index(drop=True)

    rng = np.random.default_rng(random_state)
    picked_idx: List[int] = []
    counts = df_sorted[label_col].astype(str).value_counts()
    per_attack_cap = max(80, max_rows // max(1, len(counts)))

    for lbl, cnt in counts.items():
        idx = df_sorted.index[df_sorted[label_col].astype(str) == lbl].to_numpy()
        take = min(len(idx), 600 if lbl.upper() == "BENIGN" else per_attack_cap)
        chosen = rng.choice(idx, size=take, replace=False) if len(idx) > take else idx
        picked_idx.extend(chosen.tolist())

    # Sort by original dataframe index (which is already chronologically sorted!)
    ordered = sorted(set(picked_idx))[:max_rows]
    return df_sorted.loc[ordered].reset_index(drop=True)
