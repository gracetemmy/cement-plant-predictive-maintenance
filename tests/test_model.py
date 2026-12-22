import json

import numpy as np
import pytest
from sklearn.metrics import average_precision_score

from pdm import config as C
from pdm.model import score, to_matrix


def test_bundle_loads_with_notebook_feature_order(bundle):
    assert bundle.meta["feature_columns"] == C.FEATURE_COLUMNS
    assert len(C.FEATURE_COLUMNS) == 32
    assert bundle.full.n_features_in_ == 32
    assert list(bundle.full.feature_names_in_) == C.FEATURE_COLUMNS
    assert list(bundle.sensors_only.feature_names_in_) == C.SENSOR_ONLY_FEATURES
    assert not bundle.warnings, bundle.warnings


def test_model_settings_match_notebook(bundle):
    p = bundle.full.get_params()
    assert (p["max_iter"], p["learning_rate"], p["class_weight"], p["random_state"]) == (300, 0.08, "balanced", 42)


def test_saved_model_reproduces_notebook_score(bundle, reference):
    risk = score(bundle, reference)
    assert np.allclose(risk, reference["risk"], atol=1e-12)
    assert average_precision_score(reference["label"], risk) == pytest.approx(0.958595979216796, abs=1e-9)


def test_column_order_does_not_matter(bundle, reference):
    rows = reference.head(200)
    shuffled = rows[list(reversed(rows.columns))]
    assert np.allclose(score(bundle, rows), score(bundle, shuffled))


def test_missing_input_column_raises(bundle, reference):
    with pytest.raises(KeyError, match="age_comp2"):
        to_matrix(reference.drop(columns=["age_comp2"]), C.FEATURE_COLUMNS)


def test_thresholds_are_ordered_and_stored(bundle):
    meta = json.loads(C.METADATA_PATH.read_text())
    for v in ("full", "sensors_only"):
        t = meta["thresholds"][v]
        assert 0 < t["amber"] < t["red"] < 1
        assert t["amber_point"]["precision"] >= 0.5
        assert t["red_point"]["precision"] >= 0.8
