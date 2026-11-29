"""CLI script to extract, inspect, preprocess, train, and evaluate SENTINEL AI models."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.core.config import get_settings
from ml_engine.training.train import run_training_pipeline


def main() -> None:
    parser = argparse.ArgumentParser(description="Train SENTINEL AI ML models on authentic datasets.")
    parser.add_argument("--sample-total", type=int, default=180_000, help="Stratified row budget for laptop training.")
    parser.add_argument("--imbalance-strategy", type=str, default="smote", help="original|class_weight|random_oversample|smote|random_undersample")
    args = parser.parse_args()

    settings = get_settings()
    metadata = run_training_pipeline(
        raw_dir=settings.DATA_DIR / "raw" / "cicids2017",
        source_zip_dir=settings.RAW_DATASETS_SOURCE_DIR,
        processed_dir=settings.DATA_DIR / "processed",
        sample_dir=settings.DATA_DIR / "sample",
        models_dir=settings.MODEL_ARTIFACTS_DIR,
        reports_dir=settings.REPORTS_DIR,
        stratified_sample_total=args.sample_total,
        imbalance_strategy=args.imbalance_strategy,
    )
    print(json.dumps(
        {
            "selected_model": metadata["selected_model_name"],
            "best_metrics": metadata["best_model_evaluation"]["metrics"],
            "model_comparison": [
                {
                    "model": m["model_name"],
                    "macro_f1": m["metrics"]["macro_f1"],
                    "weighted_f1": m["metrics"]["weighted_f1"],
                    "accuracy": m["metrics"]["accuracy"],
                    "train_sec": m["training_time_sec"],
                }
                for m in metadata["model_comparison"]
            ],
        },
        indent=2,
    ))


if __name__ == "__main__":
    main()
