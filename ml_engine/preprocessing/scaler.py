"""Numerical feature scaling fit strictly on training data."""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd
from sklearn.preprocessing import RobustScaler, StandardScaler


class FeatureScaler:
    """Wrapper around scikit-learn scalers with reproducible serialization."""

    def __init__(self, strategy: str = "standard") -> None:
        self.strategy = strategy
        if strategy == "robust":
            self._scaler = RobustScaler()
        else:
            self._scaler = StandardScaler()
        self.feature_names_: Optional[list[str]] = None

    def fit(self, X: pd.DataFrame) -> "FeatureScaler":
        self.feature_names_ = list(X.columns)
        arr = np.nan_to_num(X.to_numpy(dtype=np.float64), nan=0.0, posinf=0.0, neginf=0.0)
        self._scaler.fit(arr)
        return self

    def transform(self, X: pd.DataFrame) -> np.ndarray:
        arr = np.nan_to_num(X.to_numpy(dtype=np.float64), nan=0.0, posinf=0.0, neginf=0.0)
        return self._scaler.transform(arr)

    def fit_transform(self, X: pd.DataFrame) -> np.ndarray:
        self.fit(X)
        return self.transform(X)
