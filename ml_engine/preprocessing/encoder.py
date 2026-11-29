"""Label normalization, encoding, and categorical feature encoding."""

from __future__ import annotations

import re
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.preprocessing import LabelEncoder, OrdinalEncoder


def normalize_attack_label(label: str) -> str:
    """Normalize raw dataset attack labels while preserving authentic attack categories."""
    cleaned = str(label).replace("\x96", "-").replace("\ufffd", "-").replace("–", "-")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    # Fix typo in CICIDS2017 filename/label ('Infilteration' -> 'Infiltration') if encountered
    if cleaned.lower() == "infilteration":
        return "Infiltration"
    return cleaned


class FlowLabelEncoder:
    """Bidirectional label encoder preserving original-to-canonical mappings."""

    def __init__(self) -> None:
        self._encoder = LabelEncoder()
        self.raw_to_canonical: Dict[str, str] = {}
        self.classes_: List[str] = []

    def fit(self, y: pd.Series) -> "FlowLabelEncoder":
        raw_vals = [str(v).strip() for v in y.tolist()]
        canonical_vals = [normalize_attack_label(v) for v in raw_vals]
        for r, c in zip(raw_vals, canonical_vals):
            self.raw_to_canonical[r] = c
        self._encoder.fit(canonical_vals)
        self.classes_ = [str(c) for c in self._encoder.classes_]
        return self

    def transform(self, y: pd.Series) -> np.ndarray:
        canonical_vals = [normalize_attack_label(str(v)) for v in y.tolist()]
        return self._encoder.transform(canonical_vals)

    def fit_transform(self, y: pd.Series) -> np.ndarray:
        self.fit(y)
        return self.transform(y)

    def inverse_transform(self, y_encoded: np.ndarray) -> List[str]:
        return [str(v) for v in self._encoder.inverse_transform(y_encoded)]

    def get_mapping(self) -> Dict[int, str]:
        return {idx: name for idx, name in enumerate(self.classes_)}


class CategoricalFeatureEncoder:
    """Safe ordinal encoder for categorical network columns with unknown-value fallback."""

    def __init__(self) -> None:
        self.categorical_cols: List[str] = []
        self._encoder: Optional[OrdinalEncoder] = None

    def fit(self, X: pd.DataFrame, categorical_cols: List[str]) -> "CategoricalFeatureEncoder":
        self.categorical_cols = [c for c in categorical_cols if c in X.columns]
        if self.categorical_cols:
            self._encoder = OrdinalEncoder(
                handle_unknown="use_encoded_value",
                unknown_value=-1,
                encoded_missing_value=-1,
            )
            self._encoder.fit(X[self.categorical_cols].astype(str))
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        if not self.categorical_cols or self._encoder is None:
            return X
        out = X.copy()
        present = [c for c in self.categorical_cols if c in out.columns]
        if present == self.categorical_cols:
            out[self.categorical_cols] = self._encoder.transform(out[self.categorical_cols].astype(str))
        return out
