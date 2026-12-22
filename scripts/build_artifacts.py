"""Build every file the application needs, once.

Run from the repository root:

    python scripts/build_artifacts.py

It rebuilds the notebook's feature table from the raw CSVs, retrains the
notebook's model with identical settings, checks the scores still match the
notebook, then saves:

* models/model_full.joblib          the notebook's model (all 32 features)
* models/model_sensors_only.joblib  the notebook's sensors-only check (no error log)
* models/metadata.json              features, thresholds, metrics, importances
* data/reference/holdout_scores.parquet  model scores for Oct-Dec 2015
* data/sample_upload/*.csv          real extracts to try the upload page with
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pdm import config as C  # noqa: E402
from pdm import features as F  # noqa: E402

# Values printed by analysis/modelling.ipynb. The build stops if they drift.
NOTEBOOK_PR_AUC_FULL = 0.958595979216796
NOTEBOOK_PR_AUC_SENSORS = 0.897

# Risk levels are operating points on the hold-out precision-recall curve.
AMBER_MIN_PRECISION = 0.50   # the notebook's "recall at 50% precision" point
RED_MIN_PRECISION = 0.80     # four in five red alerts genuine

SAMPLE_MACHINES = [1, 6, 11, 17, 22, 35, 49, 64, 78, 99]
SAMPLE_START = pd.Timestamp("2015-12-18 06:00:00")
SAMPLE_END = pd.Timestamp("2016-01-01 06:00:00")


def threshold_for_precision(y, p, min_precision):
    """Lowest threshold (highest recall) whose precision is at least ``min_precision``."""
    prec, rec, thr = precision_recall_curve(y, p)
    ok = prec[:-1] >= min_precision
    i = int(np.argmax(rec[:-1] * ok))
    return float(thr[i])


def operating_point(y, p, threshold):
    flagged = p >= threshold
    tp = int((flagged & (y == 1)).sum())
    return {
        "threshold": threshold,
        "precision": tp / max(int(flagged.sum()), 1),
        "recall": tp / max(int((y == 1).sum()), 1),
        "flagged_periods": int(flagged.sum()),
    }


def grouped_permutation_importance(model, X, y, groups, n_repeats=5, seed=42):
    """Drop in PR-AUC when a group of features is shuffled together."""
    rng = np.random.default_rng(seed)
    base = average_precision_score(y, model.predict_proba(X)[:, 1])
    out = {}
    for name, cols in groups.items():
        drops = []
        for _ in range(n_repeats):
            Xp = X.copy()
            idx = rng.permutation(len(Xp))
            Xp[cols] = Xp[cols].to_numpy()[idx]
            drops.append(base - average_precision_score(y, model.predict_proba(Xp)[:, 1]))
        out[name] = {"mean": float(np.mean(drops)), "std": float(np.std(drops))}
    return out


def main():
    raw = F.load_raw()
    print("Building features from raw data ...")
    feat = F.add_labels(
        F.build_features(raw["telemetry"], raw["errors"], raw["maint"], raw["machines"]),
        raw["failures"])
    print("  feature table:", feat.shape)

    cutoff = pd.Timestamp(C.TRAIN_CUTOFF)
    train, test = feat[feat["datetime"] < cutoff], feat[feat["datetime"] >= cutoff]
    y_tr, y_te = train["label"], test["label"]

    print("Training the notebook model (all features) ...")
    full = HistGradientBoostingClassifier(**C.MODEL_PARAMS).fit(train[C.FEATURE_COLUMNS], y_tr)
    p_full = full.predict_proba(test[C.FEATURE_COLUMNS])[:, 1]
    pr_full = average_precision_score(y_te, p_full)
    print(f"  PR-AUC {pr_full:.6f} (notebook {NOTEBOOK_PR_AUC_FULL:.6f})")
    assert abs(pr_full - NOTEBOOK_PR_AUC_FULL) < 1e-6, "full model no longer matches the notebook"

    print("Training the sensors-only model ...")
    sens = HistGradientBoostingClassifier(**C.MODEL_PARAMS).fit(train[C.SENSOR_ONLY_FEATURES], y_tr)
    p_sens = sens.predict_proba(test[C.SENSOR_ONLY_FEATURES])[:, 1]
    pr_sens = average_precision_score(y_te, p_sens)
    print(f"  PR-AUC {pr_sens:.4f} (notebook {NOTEBOOK_PR_AUC_SENSORS})")
    assert abs(pr_sens - NOTEBOOK_PR_AUC_SENSORS) < 5e-4, "sensors-only model no longer matches"

    thresholds = {}
    for key, model_p in (("full", p_full), ("sensors_only", p_sens)):
        amber = threshold_for_precision(y_te, model_p, AMBER_MIN_PRECISION)
        red = threshold_for_precision(y_te, model_p, RED_MIN_PRECISION)
        thresholds[key] = {"amber": amber, "red": red,
                           "amber_point": operating_point(y_te.to_numpy(), model_p, amber),
                           "red_point": operating_point(y_te.to_numpy(), model_p, red)}
        print(f"  {key}: amber >= {amber:.4f}, red >= {red:.4f}")

    print("Permutation importance on the hold-out months ...")
    imp_groups = grouped_permutation_importance(full, test[C.FEATURE_COLUMNS], y_te, C.FEATURE_GROUPS)
    single = {c: [c] for c in C.FEATURE_COLUMNS if not c.startswith("model_")}
    single["Machine model"] = [f"model_{m}" for m in C.MACHINE_MODELS]
    imp_features = grouped_permutation_importance(full, test[C.FEATURE_COLUMNS], y_te, single, n_repeats=3)

    # "Typical" values for explanations and normal ranges for evidence tables:
    # taken from healthy training periods only (label 0), never from the test months.
    healthy = train.loc[train["label"] == 0, C.FEATURE_COLUMNS]
    numeric = [c for c in C.FEATURE_COLUMNS if not c.startswith("model_")]
    typical = {c: float(healthy[c].median()) for c in numeric}
    normal_range = {c: [float(healthy[c].quantile(0.05)), float(healthy[c].quantile(0.95))] for c in numeric}

    # Range of hourly readings seen during training, to warn about unusual uploads.
    tel_train = raw["telemetry"][raw["telemetry"]["datetime"] < cutoff]
    sensor_range = {s: [float(tel_train[s].min()), float(tel_train[s].max())] for s in C.SENSORS}

    C.MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(full, C.MODEL_FULL_PATH, compress=3)
    joblib.dump(sens, C.MODEL_SENSORS_PATH, compress=3)

    metadata = {
        "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "sklearn_version": sklearn.__version__,
        "model_type": "HistGradientBoostingClassifier",
        "model_params": C.MODEL_PARAMS,
        "horizon_hours": C.HORIZON_HOURS,
        "train_cutoff": C.TRAIN_CUTOFF,
        "train_rows": int(len(train)), "test_rows": int(len(test)),
        "test_positive_rate": float(y_te.mean()),
        "feature_columns": C.FEATURE_COLUMNS,
        "sensor_only_features": C.SENSOR_ONLY_FEATURES,
        "metrics": {
            "full": {"pr_auc": float(pr_full), "roc_auc": float(roc_auc_score(y_te, p_full))},
            "sensors_only": {"pr_auc": float(pr_sens), "roc_auc": float(roc_auc_score(y_te, p_sens))},
        },
        "thresholds": thresholds,
        "threshold_rule": {"amber_min_precision": AMBER_MIN_PRECISION,
                           "red_min_precision": RED_MIN_PRECISION},
        "importance_groups": imp_groups,
        "importance_features": imp_features,
        "typical_values": typical,
        "normal_range": normal_range,
        "training_sensor_range": sensor_range,
    }
    C.METADATA_PATH.write_text(json.dumps(metadata, indent=2))

    # Hold-out scores: the dashboard replays these months, which the model never saw.
    C.REFERENCE_DIR.mkdir(parents=True, exist_ok=True)
    ref = test[["machineID", "datetime", *C.FEATURE_COLUMNS, "label"]].copy()
    ref["risk"] = p_full
    ref.to_parquet(C.REFERENCE_SCORES_PATH, index=False, compression="zstd")
    print("  hold-out scores:", ref.shape)

    write_samples(raw)
    print("Done.")


def write_samples(raw):
    """Sample upload files: real extracts for ten machines, last two weeks of 2015.
    They stop before 1 Jan 2016 06:00, whose 3-hour block would hold a single reading."""
    C.SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    sel = lambda df: df[df["machineID"].isin(SAMPLE_MACHINES)]  # noqa: E731
    fmt = "%Y-%m-%d %H:%M:%S"
    tel = sel(raw["telemetry"])
    tel = tel[(tel["datetime"] >= SAMPLE_START) & (tel["datetime"] < SAMPLE_END)]
    err = sel(raw["errors"])
    err = err[(err["datetime"] >= SAMPLE_START) & (err["datetime"] < SAMPLE_END)]
    sel(raw["machines"]).to_csv(C.SAMPLE_DIR / "machines.csv", index=False)
    tel.to_csv(C.SAMPLE_DIR / "telemetry.csv", index=False, date_format=fmt)
    err.to_csv(C.SAMPLE_DIR / "errors.csv", index=False, date_format=fmt)
    mt = sel(raw["maint"])
    mt[mt["datetime"] < SAMPLE_END].to_csv(C.SAMPLE_DIR / "maintenance.csv", index=False, date_format=fmt)


if __name__ == "__main__":
    main()
