"""Data cleaning utilities for network-flow intrusion datasets."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from ml_engine.preprocessing.loader import detect_label_column, normalize_column_name
from ml_engine.preprocessing.validator import IDENTIFIER_AND_METADATA_COLUMNS, is_potential_leakage_column


def clean_raw_dataframe(
    df: pd.DataFrame,
    drop_duplicates: bool = True,
    preserve_label: bool = True,
) -> Tuple[pd.DataFrame, Optional[pd.Series], Dict[str, Any]]:
    """
    Clean raw network-flow DataFrame:
    - Normalize column names
    - Drop blank rows and embedded repeated headers
    - Replace +/-inf with NaN and coerce numeric columns
    - Drop exact duplicate rows (if requested)
    - Exclude identifier / leakage columns from ML feature matrix X
    """
    work = df.copy()
    work.columns = [normalize_column_name(str(c)) for c in work.columns]
    initial_rows = len(work)

    work = work.dropna(how="all")

    label_col = detect_label_column(list(work.columns)) if preserve_label else None
    y: Optional[pd.Series] = None

    if label_col and label_col in work.columns:
        mask_header = work[label_col].astype(str).str.strip().str.lower() != label_col.lower()
        work = work[mask_header].copy()

    duplicates_removed = 0
    if drop_duplicates:
        before = len(work)
        work = work.drop_duplicates().reset_index(drop=True)
        duplicates_removed = before - len(work)
    else:
        work = work.reset_index(drop=True)

    if label_col and label_col in work.columns:
        y = work[label_col].astype(str).str.strip()

    excluded_columns: List[str] = []
    keep_columns: List[str] = []
    for col in work.columns:
        low = col.lower()
        if label_col and low == label_col.lower():
            excluded_columns.append(col)
            continue
        if low in IDENTIFIER_AND_METADATA_COLUMNS:
            excluded_columns.append(col)
            continue
        if is_potential_leakage_column(col):
            excluded_columns.append(col)
            continue
        keep_columns.append(col)

    X = work[keep_columns].copy()

    # Coerce object columns that are actually numeric (e.g., strings with spaces or 'Infinity')
    categorical_cols: List[str] = []
    for col in X.columns:
        if pd.api.types.is_numeric_dtype(X[col]):
            X[col] = pd.to_numeric(X[col], errors="coerce")
        else:
            coerced = pd.to_numeric(X[col], errors="coerce")
            non_null_orig = int(X[col].notna().sum())
            non_null_coerced = int(coerced.notna().sum())
            if non_null_orig > 0 and (non_null_coerced / non_null_orig) >= 0.85:
                X[col] = coerced
            else:
                categorical_cols.append(col)

    # Replace positive and negative infinity with NaN
    num_cols = [c for c in X.columns if c not in categorical_cols]
    inf_replaced = 0
    if num_cols:
        arr = X[num_cols].to_numpy(dtype=np.float64, copy=True)
        inf_mask = np.isinf(arr)
        inf_replaced = int(inf_mask.sum())
        if inf_replaced > 0:
            arr[inf_mask] = np.nan
            X[num_cols] = arr

    missing_count = int(X.isna().sum().sum())

    report = {
        "initial_rows": int(initial_rows),
        "cleaned_rows": int(len(X)),
        "duplicates_removed": int(duplicates_removed),
        "infinite_values_replaced_with_nan": int(inf_replaced),
        "missing_values_before_imputation": int(missing_count),
        "excluded_identifier_or_leakage_columns": excluded_columns,
        "categorical_columns": categorical_cols,
        "numeric_columns_count": len(num_cols),
        "label_column": label_col,
    }
    return X, y, report
