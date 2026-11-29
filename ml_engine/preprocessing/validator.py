"""Validation and data-leakage checks for network intrusion datasets."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from ml_engine.preprocessing.loader import detect_label_column, normalize_column_name


# Columns that carry endpoint/temporal context for progression & replay,
# NOT to be fed directly as supervised ML features (prevents IP memorization & leakage).
IDENTIFIER_AND_METADATA_COLUMNS = {
    "flow id",
    "source ip",
    "src ip",
    "destination ip",
    "dst ip",
    "timestamp",
    "_source_file",
    "id",
}

ENDPOINT_CONTEXT_COLUMNS = {
    "flow id",
    "source ip",
    "src ip",
    "destination ip",
    "dst ip",
    "source port",
    "src port",
    "destination port",
    "dst port",
    "protocol",
    "timestamp",
}

LEAKAGE_COLUMN_PATTERN = re.compile(
    r"(?:^|[_\s-])(label|target|attack|attack_cat|ground_truth|gt|prediction|severity)(?:$|[_\s-])"
)


def is_potential_leakage_column(col_name: str) -> bool:
    return bool(LEAKAGE_COLUMN_PATTERN.search(normalize_column_name(str(col_name)).lower()))


def validate_dataframe_schema(
    df: pd.DataFrame,
    required_features: Optional[List[str]] = None,
    require_label: bool = False,
) -> Dict[str, Any]:
    """Validate an uploaded or loaded network-flow DataFrame."""
    df_cols = [normalize_column_name(str(c)) for c in df.columns]
    errors: List[str] = []
    warnings: List[str] = []

    if df.empty:
        errors.append("Dataset contains zero rows.")

    label_col = detect_label_column(df_cols)
    if require_label and label_col is None:
        errors.append("No target label column found (expected e.g. 'Label' or 'attack_cat').")

    missing_required: List[str] = []
    if required_features:
        col_set = set(df_cols)
        missing_required = [f for f in required_features if f not in col_set]
        if missing_required:
            errors.append(
                f"Missing {len(missing_required)} required model feature(s): "
                + ", ".join(missing_required[:10])
                + ("..." if len(missing_required) > 10 else "")
            )

    # Leakage & quality checks
    potential_leakage: List[str] = []
    constant_columns: List[str] = []

    for col in df.columns:
        norm = normalize_column_name(str(col)).lower()
        if label_col and norm == label_col.lower():
            continue
        if is_potential_leakage_column(col):
            potential_leakage.append(str(col))
        if not df.empty and df[col].nunique(dropna=True) <= 1:
            constant_columns.append(str(col))

    if potential_leakage:
        warnings.append(
            f"Potential target-leakage column(s) detected and excluded from ML features: {potential_leakage}"
        )
    if constant_columns:
        warnings.append(f"Detected {len(constant_columns)} constant/zero-variance column(s).")

    return {
        "valid": len(errors) == 0,
        "row_count": int(len(df)),
        "column_count": int(len(df_cols)),
        "label_column": label_col,
        "missing_required_features": missing_required,
        "potential_leakage_columns": potential_leakage,
        "constant_columns": constant_columns,
        "errors": errors,
        "warnings": warnings,
    }


def extract_event_metadata(df: pd.DataFrame) -> pd.DataFrame:
    """Preserve endpoint & timestamp context separately for attack progression and replay."""
    meta = pd.DataFrame(index=df.index)
    col_map = {normalize_column_name(str(c)).lower(): str(c) for c in df.columns}

    def pick(candidates: tuple[str, ...]) -> Optional[pd.Series]:
        for c in candidates:
            if c in col_map:
                return df[col_map[c]]
        return None

    flow_id = pick(("flow id", "id"))
    meta["flow_id"] = flow_id.astype(str) if flow_id is not None else [f"FLOW-{i:06d}" for i in range(len(df))]

    src_ip = pick(("source ip", "src ip"))
    meta["source_ip"] = src_ip.astype(str) if src_ip is not None else None

    dst_ip = pick(("destination ip", "dst ip"))
    meta["destination_ip"] = dst_ip.astype(str) if dst_ip is not None else None

    src_port = pick(("source port", "src port"))
    meta["source_port"] = pd.to_numeric(src_port, errors="coerce") if src_port is not None else np.nan

    dst_port = pick(("destination port", "dst port"))
    meta["destination_port"] = pd.to_numeric(dst_port, errors="coerce") if dst_port is not None else np.nan

    proto = pick(("protocol", "proto"))
    meta["protocol"] = proto.astype(str) if proto is not None else None

    ts = pick(("timestamp",))
    if ts is not None:
        # CICIDS2017 uses day-first DD/MM/YYYY format (with or without seconds)
        parsed = pd.to_datetime(ts, dayfirst=True, errors="coerce")
        meta["timestamp"] = parsed.dt.strftime("%Y-%m-%dT%H:%M:%S")
    else:
        meta["timestamp"] = None

    return meta
