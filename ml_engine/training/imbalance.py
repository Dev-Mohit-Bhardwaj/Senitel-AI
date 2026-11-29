"""Class imbalance handling strategies applied strictly to training splits."""

from __future__ import annotations

from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from imblearn.over_sampling import RandomOverSampler, SMOTE, SMOTENC
from imblearn.under_sampling import RandomUnderSampler
from sklearn.utils.class_weight import compute_sample_weight


IMBALANCE_STRATEGIES = (
    "original",
    "class_weight",
    "random_oversample",
    "smote",
    "random_undersample",
)


def summarize_class_distribution(
    y: np.ndarray,
    class_names: Optional[List[str]] = None,
) -> Dict[str, int]:
    """Return ordered class frequency dictionary using decoded class names when provided."""
    counts = Counter(int(v) for v in y)
    result: Dict[str, int] = {}
    for cls_idx, cnt in sorted(counts.items(), key=lambda kv: kv[1], reverse=True):
        label = class_names[cls_idx] if class_names and 0 <= cls_idx < len(class_names) else str(cls_idx)
        result[label] = int(cnt)
    return result


def compute_imbalance_ratio(y: np.ndarray) -> float:
    """Compute majority-to-minority class count ratio."""
    counts = list(Counter(int(v) for v in y).values())
    if not counts:
        return 1.0
    min_c = max(1, min(counts))
    return round(max(counts) / min_c, 2)


def apply_imbalance_strategy(
    X_train: np.ndarray,
    y_train: np.ndarray,
    strategy: str = "smote",
    categorical_indices: Optional[List[int]] = None,
    max_samples_per_class: int = 15000,
    min_samples_per_class: int = 500,
    random_state: int = 42,
) -> Tuple[np.ndarray, np.ndarray, Optional[np.ndarray], Dict[str, Any]]:
    """
    Apply a chosen imbalance-handling method exclusively to X_train, y_train.
    Never call on test or validation splits.
    Returns (X_res, y_res, sample_weights, report_dict).
    """
    if strategy not in IMBALANCE_STRATEGIES:
        raise ValueError(f"Unknown imbalance strategy {strategy!r}. Expected one of {IMBALANCE_STRATEGIES}")

    before_counts = Counter(int(v) for v in y_train)
    before_ratio = compute_imbalance_ratio(y_train)
    sample_weights: Optional[np.ndarray] = None

    if strategy == "original":
        X_res, y_res = X_train, y_train
    elif strategy == "class_weight":
        X_res, y_res = X_train, y_train
        sample_weights = compute_sample_weight(class_weight="balanced", y=y_train)
    elif strategy == "random_undersample":
        # Downsample majority classes toward median/min floor while preserving rare classes
        non_rare = sorted(before_counts.values())
        target_cap = max(min_samples_per_class, int(np.median(non_rare)))
        target_cap = min(target_cap, max_samples_per_class)
        sampling_dict = {cls: min(cnt, target_cap) for cls, cnt in before_counts.items()}
        rus = RandomUnderSampler(sampling_strategy=sampling_dict, random_state=random_state)
        X_res, y_res = rus.fit_resample(X_train, y_train)
    elif strategy == "random_oversample":
        # Cap huge majority class first if needed, then oversample minority classes
        under_dict = {cls: min(cnt, max_samples_per_class) for cls, cnt in before_counts.items()}
        rus = RandomUnderSampler(sampling_strategy=under_dict, random_state=random_state)
        X_tmp, y_tmp = rus.fit_resample(X_train, y_train)
        tmp_counts = Counter(int(v) for v in y_tmp)
        target_floor = min(max_samples_per_class, max(min_samples_per_class, int(np.median(list(tmp_counts.values())))))
        over_dict = {cls: max(cnt, target_floor) for cls, cnt in tmp_counts.items()}
        ros = RandomOverSampler(sampling_strategy=over_dict, random_state=random_state)
        X_res, y_res = ros.fit_resample(X_tmp, y_tmp)
    elif strategy == "smote":
        # First bound ultra-large majority classes to keep memory laptop-friendly
        under_dict = {cls: min(cnt, max_samples_per_class) for cls, cnt in before_counts.items()}
        rus = RandomUnderSampler(sampling_strategy=under_dict, random_state=random_state)
        X_tmp, y_tmp = rus.fit_resample(X_train, y_train)
        tmp_counts = Counter(int(v) for v in y_tmp)

        # Ensure every class has at least 2 samples before SMOTE (if a class has 1 sample, replicate once)
        rare_fix = {cls: max(cnt, 6) for cls, cnt in tmp_counts.items() if cnt < 6}
        if rare_fix:
            ros_pre = RandomOverSampler(sampling_strategy=rare_fix, random_state=random_state)
            X_tmp, y_tmp = ros_pre.fit_resample(X_tmp, y_tmp)
            tmp_counts = Counter(int(v) for v in y_tmp)

        target_floor = min(max_samples_per_class, max(min_samples_per_class, int(np.median(list(tmp_counts.values())))))
        over_dict = {cls: max(cnt, target_floor) for cls, cnt in tmp_counts.items()}
        min_cls_cnt = min(tmp_counts.values())
        k_neighbors = max(1, min(5, min_cls_cnt - 1))

        if categorical_indices:
            sampler = SMOTENC(
                categorical_features=categorical_indices,
                sampling_strategy=over_dict,
                k_neighbors=k_neighbors,
                random_state=random_state,
            )
        else:
            sampler = SMOTE(
                sampling_strategy=over_dict,
                k_neighbors=k_neighbors,
                random_state=random_state,
            )
        X_res, y_res = sampler.fit_resample(X_tmp, y_tmp)
    else:
        X_res, y_res = X_train, y_train

    after_counts = Counter(int(v) for v in y_res)
    after_ratio = compute_imbalance_ratio(y_res)

    report = {
        "strategy": strategy,
        "train_rows_before": int(len(y_train)),
        "train_rows_after": int(len(y_res)),
        "imbalance_ratio_before": before_ratio,
        "imbalance_ratio_after": after_ratio,
        "uses_sample_weights": sample_weights is not None,
        "distribution_before": {str(k): int(v) for k, v in sorted(before_counts.items())},
        "distribution_after": {str(k): int(v) for k, v in sorted(after_counts.items())},
    }
    return X_res, y_res, sample_weights, report
