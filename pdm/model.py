"""Load the saved models and score feature tables.

The models are trained once by ``scripts/build_artifacts.py``; this module only
loads them. Features are always passed in the exact training column order.
"""
from __future__ import annotations

import json
import warnings
from dataclasses import dataclass, field

import joblib
import numpy as np
import pandas as pd
import sklearn

from . import config as C


class ModelNotBuiltError(RuntimeError):
    """Raised when the model files are missing."""


@dataclass
class ModelBundle:
    full: object
    sensors_only: object
    meta: dict
    warnings: list[str] = field(default_factory=list)

    def features_for(self, variant: str) -> list[str]:
        return self.meta["feature_columns"] if variant == "full" else self.meta["sensor_only_features"]

    def thresholds(self, variant: str = "full") -> dict:
        t = self.meta["thresholds"][variant]
        return {"amber": t["amber"], "red": t["red"]}

    def estimator(self, variant: str):
        return self.full if variant == "full" else self.sensors_only


def load_bundle() -> ModelBundle:
    missing = [p.name for p in (C.MODEL_FULL_PATH, C.MODEL_SENSORS_PATH, C.METADATA_PATH) if not p.exists()]
    if missing:
        raise ModelNotBuiltError(
            f"Model files not found: {', '.join(missing)}. Run `python scripts/build_artifacts.py`.")
    meta = json.loads(C.METADATA_PATH.read_text())
    notes = []
    if meta.get("sklearn_version") != sklearn.__version__:
        notes.append(f"The model was saved with scikit-learn {meta.get('sklearn_version')} but "
                     f"{sklearn.__version__} is installed. Install the version in requirements.txt.")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        full = joblib.load(C.MODEL_FULL_PATH)
        sens = joblib.load(C.MODEL_SENSORS_PATH)
    if list(meta["feature_columns"]) != C.FEATURE_COLUMNS:
        raise RuntimeError("Saved feature order does not match pdm/config.py. Rebuild the model.")
    return ModelBundle(full, sens, meta, notes)


def to_matrix(features: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Select model inputs in training order, with training dtypes."""
    missing = [c for c in columns if c not in features.columns]
    if missing:
        raise KeyError(f"Missing model inputs: {', '.join(missing)}")
    X = features[columns].copy()
    for c in columns:
        X[c] = X[c].astype(bool) if c.startswith("model_") else pd.to_numeric(X[c]).astype(float)
    return X


def score(bundle: ModelBundle, features: pd.DataFrame, variant: str = "full") -> np.ndarray:
    """Probability-like risk score (0 to 1) that the machine fails within 48 h."""
    if features.empty:
        return np.array([], dtype=float)
    X = to_matrix(features, bundle.features_for(variant))
    return bundle.estimator(variant).predict_proba(X)[:, 1]
