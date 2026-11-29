"""Leakage-free within-flow feature engineering for network traffic records."""

from __future__ import annotations

from typing import List

import numpy as np
import pandas as pd


ENGINEERED_FEATURES: List[str] = [
    "Fwd_Bwd_Packet_Ratio",
    "Fwd_Bwd_Bytes_Ratio",
    "Avg_Bytes_Per_Packet",
    "Flow_Duration_Sec",
]


def engineer_flow_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute stateless within-flow derived features using only single-flow observables.
    Safely handles missing source columns by falling back to 0.0 so schemas remain consistent.
    """
    out = df.copy()
    col_lookup = {c.lower(): c for c in out.columns}

    def get_num(candidates: tuple[str, ...]) -> pd.Series:
        for name in candidates:
            if name in col_lookup:
                return pd.to_numeric(out[col_lookup[name]], errors="coerce").fillna(0.0)
        return pd.Series(0.0, index=out.index, dtype=np.float64)

    fwd_pkts = get_num(("total fwd packets", "tot fwd pkts", "spkts"))
    bwd_pkts = get_num(("total backward packets", "tot bwd pkts", "dpkts"))
    fwd_bytes = get_num(("total length of fwd packets", "totlen fwd pkts", "sbytes"))
    bwd_bytes = get_num(("total length of bwd packets", "totlen bwd pkts", "dbytes"))
    duration = get_num(("flow duration", "dur"))

    eps = 1e-6
    out["Fwd_Bwd_Packet_Ratio"] = np.clip(fwd_pkts / (np.abs(bwd_pkts) + 1.0), 0.0, 1e6)
    out["Fwd_Bwd_Bytes_Ratio"] = np.clip(fwd_bytes / (np.abs(bwd_bytes) + 1.0), 0.0, 1e6)
    total_pkts = np.maximum(fwd_pkts + bwd_pkts, 0.0)
    total_bytes = np.maximum(fwd_bytes + bwd_bytes, 0.0)
    out["Avg_Bytes_Per_Packet"] = np.where(total_pkts > eps, total_bytes / (total_pkts + eps), 0.0)
    # CICIDS flow duration is in microseconds; convert safely
    scale = 1e6 if duration.abs().median() > 1000 else 1.0
    out["Flow_Duration_Sec"] = np.clip(duration / scale, 0.0, 1e6)

    return out
