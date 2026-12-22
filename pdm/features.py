"""Feature engineering, reproduced step for step from
``analysis/data preprocessing.ipynb`` (cells 53 to 69).

Every transformation here matches the notebook so the saved model sees inputs
built exactly the way its training data was built. ``tests/test_features.py``
checks the output against the notebook's own ``feature_table.csv``.
"""
from __future__ import annotations

import pandas as pd

from . import config as C


def build_features(telemetry: pd.DataFrame,
                   errors: pd.DataFrame | None,
                   maintenance: pd.DataFrame,
                   machines: pd.DataFrame,
                   drop_incomplete: bool = True) -> pd.DataFrame:
    """Turn raw logs into the model's feature table, one row per machine per 3 h.

    ``errors`` may be ``None`` (no error log available); error features are then
    filled with 0 and should be scored with the sensors-only model.
    """
    tel = telemetry[["datetime", "machineID", *C.SENSORS]].copy()

    # 1. Average hourly telemetry into 3-hour blocks per machine.
    feat = (tel.set_index("datetime").groupby("machineID")[C.SENSORS]
            .resample(C.RESAMPLE_RULE).mean().reset_index())
    feat = feat.sort_values(["machineID", "datetime"]).reset_index(drop=True)

    # 2. Rolling sensor features: 24 h mean, 24 h std, 72 h mean, drift.
    group = feat.groupby("machineID")
    for s in C.SENSORS:
        feat[f"{s}_mean_24h"] = group[s].transform(
            lambda x: x.rolling(C.WINDOW_24H, min_periods=1).mean()).reset_index(drop=True)
        feat[f"{s}_std_24h"] = group[s].transform(
            lambda x: x.rolling(C.WINDOW_24H, min_periods=1).std()).reset_index(drop=True)
        feat[f"{s}_mean_72h"] = group[s].transform(
            lambda x: x.rolling(C.WINDOW_72H, min_periods=1).mean()).reset_index(drop=True)
        feat[f"{s}_drift"] = feat[f"{s}_mean_24h"] - feat[f"{s}_mean_72h"]

    # 3. Error events counted on the same 3-hour clock, then trailing sums.
    if errors is not None and len(errors):
        err = (errors[["datetime", "machineID", "errorID"]].set_index("datetime")
               .groupby("machineID")[["errorID"]].resample(C.RESAMPLE_RULE).count()
               .reset_index().rename(columns={"errorID": "error_count"}))
        feat = feat.merge(err, on=["machineID", "datetime"], how="left")
        feat["error_count"] = feat["error_count"].fillna(0)
    else:
        feat["error_count"] = 0.0
    grp = feat.sort_values(["machineID", "datetime"]).groupby("machineID")
    feat["errors_24h"] = grp["error_count"].transform(
        lambda x: x.rolling(C.WINDOW_24H, min_periods=1).sum()).reset_index(drop=True)
    feat["errors_48h"] = grp["error_count"].transform(
        lambda x: x.rolling(C.WINDOW_48H, min_periods=1).sum()).reset_index(drop=True)

    # 4. Hours since each component was last replaced (backward-looking only).
    feat = feat.sort_values("datetime")
    for comp in C.COMPONENTS:
        cm = (maintenance.loc[maintenance["comp"] == comp, ["machineID", "datetime"]]
              .sort_values("datetime").copy())
        cm["last_replacement_"] = cm["datetime"]
        feat = pd.merge_asof(feat, cm, on="datetime", by="machineID", direction="backward")
        feat[f"age_{comp}"] = (feat["datetime"] - feat["last_replacement_"]).dt.total_seconds() / 3600
        feat = feat.drop(columns=["last_replacement_"])
    feat = feat.sort_values(["machineID", "datetime"])

    # 5. Static machine information: age and one-hot machine model.
    feat = feat.merge(machines[["machineID", "model", "age"]], on="machineID", how="left")
    for m in C.MACHINE_MODELS:
        feat[f"model_{m}"] = feat["model"] == m
    feat = feat.drop(columns=["model"])

    feat = feat[["machineID", "datetime", *C.FEATURE_COLUMNS]]
    if drop_incomplete:
        # The notebook drops rows with any missing value: the first 3-hour block
        # of each machine has no standard deviation yet.
        feat = feat.dropna()
    return feat.reset_index(drop=True)


def add_labels(features: pd.DataFrame, failures: pd.DataFrame,
               horizon_hours: int = C.HORIZON_HOURS) -> pd.DataFrame:
    """Label = 1 when the machine fails within the next ``horizon_hours``
    (notebook cell 65: window is [failure - horizon, failure))."""
    out = features.copy()
    out["label"] = 0
    w = pd.Timedelta(hours=horizon_hours)
    for f in failures.itertuples():
        mask = ((out["machineID"] == f.machineID)
                & (out["datetime"] >= f.datetime - w)
                & (out["datetime"] < f.datetime))
        out.loc[mask, "label"] = 1
    return out


def load_raw(directory=C.ANALYSIS_DIR) -> dict[str, pd.DataFrame]:
    """Load the five source tables from the analysis folder."""
    d = {}
    for name in ("telemetry", "errors", "maint", "failures"):
        d[name] = pd.read_csv(directory / f"PdM_{name}.csv", parse_dates=["datetime"])
    d["machines"] = pd.read_csv(directory / "PdM_machines.csv")
    return d
