"""Model comparison and imbalance strategy benchmarking."""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedShuffleSplit
from sklearn.tree import DecisionTreeClassifier
from xgboost import XGBClassifier

from ml_engine.training.evaluate import evaluate_classifier
from ml_engine.training.imbalance import IMBALANCE_STRATEGIES, apply_imbalance_strategy, summarize_class_distribution


def build_candidate_models(num_classes: int, random_state: int = 42) -> Dict[str, Dict[str, Any]]:
    """Define supervised classifiers and lightweight hyperparameter candidates."""
    return {
        "Random Forest": {
            "factory": lambda params: RandomForestClassifier(
                n_estimators=params["n_estimators"],
                max_depth=params["max_depth"],
                min_samples_leaf=params["min_samples_leaf"],
                n_jobs=-1,
                random_state=random_state,
            ),
            "param_grid": [
                {"n_estimators": 120, "max_depth": 22, "min_samples_leaf": 2},
                {"n_estimators": 180, "max_depth": None, "min_samples_leaf": 1},
            ],
        },
        "XGBoost": {
            "factory": lambda params: XGBClassifier(
                n_estimators=params["n_estimators"],
                max_depth=params["max_depth"],
                learning_rate=params["learning_rate"],
                subsample=0.85,
                colsample_bytree=0.85,
                objective="multi:softprob" if num_classes > 2 else "binary:logistic",
                eval_metric="mlogloss" if num_classes > 2 else "logloss",
                tree_method="hist",
                n_jobs=-1,
                random_state=random_state,
            ),
            "param_grid": [
                {"n_estimators": 120, "max_depth": 6, "learning_rate": 0.12},
                {"n_estimators": 180, "max_depth": 8, "learning_rate": 0.08},
            ],
        },
        "Decision Tree": {
            "factory": lambda params: DecisionTreeClassifier(
                max_depth=params["max_depth"],
                min_samples_leaf=params["min_samples_leaf"],
                random_state=random_state,
            ),
            "param_grid": [
                {"max_depth": 18, "min_samples_leaf": 2},
                {"max_depth": 28, "min_samples_leaf": 1},
            ],
        },
        "Logistic Regression": {
            "factory": lambda params: LogisticRegression(
                C=params["C"],
                max_iter=350,
                random_state=random_state,
            ),
            "param_grid": [
                {"C": 1.0},
            ],
        },
    }


def _fit_with_optional_weights(
    model: Any,
    X: np.ndarray,
    y: np.ndarray,
    sample_weight: Optional[np.ndarray],
) -> Any:
    if sample_weight is not None:
        try:
            model.fit(X, y, sample_weight=sample_weight)
            return model
        except TypeError:
            pass
    model.fit(X, y)
    return model


def compare_imbalance_strategies(
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_val: np.ndarray,
    y_val: np.ndarray,
    class_names: List[str],
    feature_names: List[str],
    categorical_indices: Optional[List[int]] = None,
    random_state: int = 42,
) -> Dict[str, Any]:
    """
    Evaluate all 5 imbalance-handling strategies using a consistent DecisionTree/RandomForest
    benchmark on a held-out validation split (never touching test data).
    """
    original_dist = summarize_class_distribution(y_train, class_names)
    results: List[Dict[str, Any]] = []
    distributions: Dict[str, Dict[str, int]] = {"original": original_dist}

    for strategy in IMBALANCE_STRATEGIES:
        X_res, y_res, sw, imb_report = apply_imbalance_strategy(
            X_train,
            y_train,
            strategy=strategy,
            categorical_indices=categorical_indices,
            random_state=random_state,
        )
        distributions[strategy] = summarize_class_distribution(y_res, class_names)

        clf = RandomForestClassifier(
            n_estimators=80,
            max_depth=20,
            n_jobs=-1,
            random_state=random_state,
        )
        t0 = time.perf_counter()
        _fit_with_optional_weights(clf, X_res, y_res, sw)
        dur = time.perf_counter() - t0

        eval_res = evaluate_classifier(
            clf,
            X_val,
            y_val,
            class_names=class_names,
            feature_names=feature_names,
            model_name="Random Forest (Imbalance Benchmark)",
            training_time_sec=dur,
            imbalance_strategy=strategy,
        )
        results.append(
            {
                "strategy": strategy,
                "train_rows_before": imb_report["train_rows_before"],
                "train_rows_after": imb_report["train_rows_after"],
                "imbalance_ratio_before": imb_report["imbalance_ratio_before"],
                "imbalance_ratio_after": imb_report["imbalance_ratio_after"],
                "macro_f1": eval_res["metrics"]["macro_f1"],
                "weighted_f1": eval_res["metrics"]["weighted_f1"],
                "accuracy": eval_res["metrics"]["accuracy"],
                "training_time_sec": eval_res["training_time_sec"],
            }
        )

    best_strategy_entry = max(results, key=lambda r: (r["macro_f1"], r["weighted_f1"]))
    return {
        "best_strategy": best_strategy_entry["strategy"],
        "comparison": results,
        "distributions": distributions,
    }


def train_and_compare_models(
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_test: np.ndarray,
    y_test: np.ndarray,
    class_names: List[str],
    feature_names: List[str],
    imbalance_strategy: str = "smote",
    categorical_indices: Optional[List[int]] = None,
    random_state: int = 42,
) -> Tuple[Any, Dict[str, Any], List[Dict[str, Any]], Dict[str, Any]]:
    """
    Tune hyperparameters using an internal stratified validation split from X_train,
    train all candidate algorithms with the selected imbalance strategy,
    evaluate strictly on X_test, and select best model by Macro F1 (not accuracy).
    """
    # Internal validation split strictly from X_train for tuning & imbalance benchmarking
    splitter = StratifiedShuffleSplit(n_splits=1, test_size=0.15, random_state=random_state)
    sub_train_idx, val_idx = next(splitter.split(X_train, y_train))
    X_sub, y_sub = X_train[sub_train_idx], y_train[sub_train_idx]
    X_val, y_val = X_train[val_idx], y_train[val_idx]

    imbalance_benchmark = compare_imbalance_strategies(
        X_sub,
        y_sub,
        X_val,
        y_val,
        class_names=class_names,
        feature_names=feature_names,
        categorical_indices=categorical_indices,
        random_state=random_state,
    )

    chosen_strategy = imbalance_strategy or imbalance_benchmark["best_strategy"]

    X_sub_res, y_sub_res, sw_sub, _ = apply_imbalance_strategy(
        X_sub,
        y_sub,
        strategy=chosen_strategy,
        categorical_indices=categorical_indices,
        random_state=random_state,
    )

    X_full_res, y_full_res, sw_full, final_imb_report = apply_imbalance_strategy(
        X_train,
        y_train,
        strategy=chosen_strategy,
        categorical_indices=categorical_indices,
        random_state=random_state,
    )

    candidates = build_candidate_models(num_classes=len(class_names), random_state=random_state)
    all_evaluations: List[Dict[str, Any]] = []
    trained_models: Dict[str, Any] = {}

    for model_name, spec in candidates.items():
        best_params = spec["param_grid"][0]
        best_val_macro_f1 = -1.0

        # Hyperparameter search on internal validation split (never X_test!)
        for params in spec["param_grid"]:
            clf_tune = spec["factory"](params)
            _fit_with_optional_weights(clf_tune, X_sub_res, y_sub_res, sw_sub)
            val_eval = evaluate_classifier(
                clf_tune,
                X_val,
                y_val,
                class_names=class_names,
                feature_names=feature_names,
                model_name=model_name,
                training_time_sec=0.0,
                imbalance_strategy=chosen_strategy,
            )
            if val_eval["metrics"]["macro_f1"] > best_val_macro_f1:
                best_val_macro_f1 = val_eval["metrics"]["macro_f1"]
                best_params = params

        # Refit on full resampled training set with best hyperparameters
        final_clf = spec["factory"](best_params)
        t0 = time.perf_counter()
        _fit_with_optional_weights(final_clf, X_full_res, y_full_res, sw_full)
        train_duration = time.perf_counter() - t0

        test_eval = evaluate_classifier(
            final_clf,
            X_test,
            y_test,
            class_names=class_names,
            feature_names=feature_names,
            model_name=model_name,
            training_time_sec=train_duration,
            imbalance_strategy=chosen_strategy,
        )
        test_eval["best_hyperparameters"] = best_params
        test_eval["validation_macro_f1"] = round(best_val_macro_f1, 4)

        all_evaluations.append(test_eval)
        trained_models[model_name] = final_clf

    # Select best model strictly by Macro F1 (tie-break by Weighted F1)
    best_eval = max(
        all_evaluations,
        key=lambda e: (e["metrics"]["macro_f1"], e["metrics"]["weighted_f1"]),
    )
    best_model = trained_models[best_eval["model_name"]]
    return best_model, best_eval, all_evaluations, {
        "selected_strategy": chosen_strategy,
        "final_training_resampling": final_imb_report,
        "strategy_benchmark": imbalance_benchmark,
    }
