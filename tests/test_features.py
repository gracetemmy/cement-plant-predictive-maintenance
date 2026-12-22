import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pdm import config as C
from pdm.features import add_labels, build_features, load_raw


@pytest.fixture(scope="module")
def raw():
    return load_raw()


def test_rebuilt_features_match_reference_rows(raw, reference):
    """Features rebuilt for a few machines equal the stored hold-out features."""
    ids = [3, 42, 77]
    sel = lambda df: df[df["machineID"].isin(ids)]  # noqa: E731
    feats = build_features(sel(raw["telemetry"]), sel(raw["errors"]), sel(raw["maint"]), sel(raw["machines"]))
    ref = reference[reference["machineID"].isin(ids)]
    merged = ref.merge(feats, on=["machineID", "datetime"], suffixes=("_ref", ""))
    assert len(merged) == len(ref)
    for c in C.FEATURE_COLUMNS:
        assert np.allclose(merged[c].astype(float), merged[f"{c}_ref"].astype(float), atol=1e-9), c


def test_feature_table_shape_and_label_rate(raw):
    feats = add_labels(build_features(raw["telemetry"], raw["errors"], raw["maint"], raw["machines"]),
                       raw["failures"])
    assert feats.shape == (292000, 35)          # notebook: (292000, 35)
    assert feats["label"].mean() == pytest.approx(0.038702054794520546)   # notebook value
    assert list(feats.columns[2:-1]) == C.FEATURE_COLUMNS


@pytest.mark.skipif(not os.environ.get("NOTEBOOK_FEATURE_TABLE"),
                    reason="set NOTEBOOK_FEATURE_TABLE to the notebook's feature_table.csv to run")
def test_matches_notebook_feature_table_exactly(raw):
    nb = pd.read_csv(Path(os.environ["NOTEBOOK_FEATURE_TABLE"]), parse_dates=["datetime"])
    feats = add_labels(build_features(raw["telemetry"], raw["errors"], raw["maint"], raw["machines"]),
                       raw["failures"])
    assert list(feats.columns) == list(nb.columns)
    a = feats.sort_values(["machineID", "datetime"]).reset_index(drop=True)
    b = nb.sort_values(["machineID", "datetime"]).reset_index(drop=True)
    assert (a["datetime"] == b["datetime"]).all()
    for c in a.columns.drop("datetime"):
        assert np.allclose(a[c].astype(float), b[c].astype(float), atol=1e-9), c


def test_no_error_log_gives_zero_error_features(raw):
    sel = lambda df: df[df["machineID"] == 5]  # noqa: E731
    feats = build_features(sel(raw["telemetry"]), None, sel(raw["maint"]), sel(raw["machines"]))
    assert (feats[C.ERROR_FEATURES] == 0).all().all()
